# -*- coding: utf-8 -*-
# cb-gen: 2027010206 — SỐ ĐỜI của file (chỉ tăng). sua-tat-ca / cloudphoned KHÔNG cài file có số đời nhỏ hơn file đang chạy (chống tải nhầm bản cũ lên GitHub).
# =====================================================================================================
#  bluestream.py — PHÁT HÌNH v2 cho APP PC + APP ANDROID (web không phát hình nữa)
#
#  Đường hình:  cửa sổ giả lập trên Windows (quay bằng Windows Graphics Capture, chạy ngầm vẫn quay được)
#               → nén bằng card NVIDIA (NVENC; card hết phiên → CPU x264) → mỗi khung 1 gói → app giải mã bằng phần cứng
#               Windows không quay được cửa sổ (Windows 10 trước 1903, VD 1511) → hình lấy THẲNG từ Android: scrcpy-server 2.4
#               (video=true) mã hoá H.264 ngay trong máy → không cần quay cửa sổ / ffmpeg (CAPTURE=scrcpy | gdi | wgc để ép)
#  Đường chạm:  app → máy chủ → scrcpy-server 2.4 (chỉ điều khiển, không phát hình) chạy trong máy Android
#  Kết nối:     TRỰC TIẾP  TLS cổng STREAM_PORT (8189, modem phải mở cổng TCP về máy này)   ← nhanh nhất
#               DỰ PHÒNG   WebSocket 127.0.0.1:STREAM_WS_PORT (8020) qua đường hầm Cloudflare (STREAM_WS=wss://…)
#  Giao thức:   BRS2 — docs/STREAM-PROTOCOL.md
#
#  Mở cổng:     máy chủ TỰ mở cổng TCP STREAM_PORT trên modem bằng UPnP-IGD (lúc chạy + mỗi 30 phút) — modem tắt UPnP thì mở tay
#  Máy ngủ:     ghi redroid/viewers.json (máy nào đang có người xem) cho `phonectl idle`; khách mở máy đang NGỦ → `phonectl wake`
#               (web / app Android: "đang thức dậy", tự thử lại · app PC: giữ kết nối tới khi máy lên) — bản 11/12a
#  Web thẳng:   trình duyệt (web, iPhone) nối THẲNG vào chính cổng TLS của app: wss://dN.<miền>:STREAM_PORT/v2/stream —
#               SNI dN.<miền> → chứng chỉ Let's Encrypt (tự xin / gia hạn bằng mã Cloudflare CF_DNS_TOKEN), tên tự trỏ IP nhà
#               mạng; app nối bằng IP vẫn chứng chỉ tự ký cũ. Bật 1 lần: python bluestream.py --webdirect — bản 11/12b
# 14/12b · #145/#146: đo thực tế máy thật S25 Ultra 5G Viettel → khắc phục triệt để 4 nguyên nhân lag di động so với Wi-Fi:
#               (1) cbrtc 14.12b: rải khung khoá I-frame êm (paceKeySpread ≤ 35 Mbps · lô 2 gói · ≤ 45 ms, chống burst 200+ Mbps làm trạm 4G/5G rớt gói) +
#               giãn báo R_CONG "pli" ≥ 4 giây & đặt lại pliAt (diệt tận gốc vòng xoáy hạ 19 Mbps → 180 kbps dù băng thông ước lượng 30 Mbps) ·
#               (2) nâng bitrate tức thì ngay khi vào UDP (t="on" → 3500 kbps 4G/5G · 4800 kbps Wi-Fi, hết 12 giây đầu mờ 592p & 15 FPS) ·
#               (3) bộ đệm playout-delay 10,50 ms (giảm ½ độ trễ chống giật trên 4G/5G cho cảm giác mượt như Wi-Fi) ·
#               (4) tăng tốc độ dò lên khi đường sạch (×1,28 / 3s) & thoát sớm chế độ giữ trần chậm sau 15 giây yên tuyệt đối (hết kẹt 5 phút)
# 14/12a · #144: kết nối thế hệ mới chống lag & ping cao trên mạng di động 4G/5G — cbrtc 14.12a (Multi-TURN · TURNS TLS 5349/443 ·
#               Cloudflare Realtime TURN Anycast = đường 1.1.1.1 tích hợp không cần cài app · DataChannel in_fast unordered cho vuốt/kéo) ·
#               cấp ICE/TURN cho cả client · tự nâng cấp nóng P2P → Relay khi P2P bị bóp QoS (cứu cả iPhone Safari không gửi net="c") ·
#               tách kênh điều khiển Dual-Channel (mode="ctl" riêng cho Touch/Key/Ping) + chống bufferbloat TCP trên 4G/5G
# 13/12b · #142/#143: 4G/5G hết đứng 0–4 FPS + né bóp QoS nhà mạng — cbrtc 13.12b (MTU 1100 an toàn IPv6/464XLAT 1280 · giãn PLI 800 ms ·
#               báo R_CONG "pli" · TURN VPS riêng cho 4G/5G bằng ICETransportPolicyRelay) · khởi đầu nhẹ trên 4G/5G và lúc bắt tay UDP (kể cả Nét 2K) ·
#               không xả 60 FPS qua TCP lúc chờ nối UDP (hết dội ping > 2000 ms) · phát hiện kẹt giải mã phía app (pk ≥ 15, fd ≤ 2) → hạ bitrate + hạ cỡ nhanh trên 4G/5G
# 13/12a · #131: phiên đăng nhập bị xoá (khách đổi mật khẩu / đăng xuất thiết bị) → ngắt máy đang mở ≤ 20–35 giây (SQL v98 cb_session_alive)
#  Chạy:  python bluestream.py            (bảng BlueRoblox tự chạy — dịch vụ "phat-hinh")
#         python bluestream.py --selftest (máy Linux/thử: nguồn hình giả, không cần đăng nhập)
#         python bluestream.py --upnp     (thử mở cổng trên modem bằng UPnP 1 lần, in kết quả — không chạy máy chủ)
#         python bluestream.py --netcheck [--fix]  (chẩn đoán đường nối thẳng: IP modem / CGNAT / cổng; --fix: tự đổi sang cổng mở được)
#  cloudphone.conf:  STREAM_PORT=8189 · STREAM_WS_PORT=8020 · STREAM_WS=wss://stream.blueroblox.shop/v2/stream
#                    STREAM_PUBLIC_IP= (trống = tự dò) · STREAM_CPU=1 (luôn nén CPU) · NVENC_MAX=5 · UPNP=0 (không tự mở cổng)
# =====================================================================================================
import asyncio, base64, collections, ctypes, datetime, hashlib, hmac, json, logging, os, queue, random, re, secrets, select, socket, ssl, struct, subprocess, sys, threading, time
import urllib.error, urllib.parse, urllib.request
import xml.etree.ElementTree as ET


def _ssl_ca_extra():
    """28/11f · Windows cũ (10 1511 Lite): kho chứng chỉ gốc của Windows có thể thiếu → tải scrcpy-server / cbvideo / FFmpeg từ GitHub báo
       CERTIFICATE_VERIFY_FAILED. Nạp THÊM bộ chứng chỉ gốc Mozilla có sẵn trên máy (certifi / bản trong pip / CloudBlue PC) — chỉ thêm, không bớt."""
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

WIN = os.name == "nt"
B = os.path.dirname(os.path.abspath(__file__))
RTC = os.path.join(B, "rtc"); os.makedirs(RTC, exist_ok=True)
NOWIN = 0x08000000 if WIN else 0
SELFTEST = "--selftest" in sys.argv


# 22/12a · ĐỒNG HỒ ĐỘ PHÂN GIẢI CAO cho giờ khung (pts). time.monotonic() trên Windows chỉ nhích mỗi 15,6 ms → nhãn giờ RTP của khung
#   30 FPS ra 31 / 47 ms xen kẽ (đo thật 22/12 trên web: 622 khung 31 ms · 110 khung 47 ms) → app / web phát theo nhãn = GIẬT dù mạng sạch.
#   hr_mono() cùng gốc với time.monotonic() lúc nạp file nhưng chính xác tới micro giây (perf_counter). Mọi phép trừ với pts dùng hr_mono().
_HR0 = (time.perf_counter(), time.monotonic())


def hr_mono():
    return _HR0[1] + (time.perf_counter() - _HR0[0])


def hr_us():
    return int(hr_mono() * 1e6)


class PtsMap:
    """22/12a · quy giờ khung của NGUỒN (pts máy Android / nhãn RTP của bộ nén, micro giây, tăng dần) về hr_mono của máy chủ: giữ đúng
       NHỊP nguồn (khung cách 33,3 ms ra đúng 33,3 ms) thay vì giờ nhận (dồn theo adb / bộ nén / mạng). Gốc bám độ trễ NHỎ NHẤT đã thấy
       → nhãn không vượt giờ thật; trễ tăng > 150 ms (máy treo / lệch đồng hồ) hoặc pts lùi / đứng / nhảy > 2 giây → đặt lại gốc theo giờ nhận."""
    RESYNC_US = 150_000

    def __init__(self):
        self.base = None; self.last = None; self.out = 0

    def map(self, src_us):
        now = hr_us(); last = self.last; self.last = src_us
        if src_us <= 0 or last is None or src_us <= last or src_us - last > 2_000_000:
            self.base = (now - src_us) if src_us > 0 else None
            ts = now
        else:
            cand = now - src_us; b = self.base
            if b is None or cand < b or cand - b > self.RESYNC_US: self.base = b = cand
            ts = b + src_us
        if ts <= self.out: ts = self.out + 1                      # luôn tăng (cbrtc: 2 khung cùng nhãn → tự đoán 16 ms)
        self.out = ts
        return ts


class TsGrid:
    """22/12b · NHÃN THỜI GIAN KHUNG ĐI UDP ĐỀU NHỊP. Giờ khung của máy (pts) rung ±1–3 ms quanh nhịp thật (đo 22/12 trên web: chỉ 81 % khung
       cách đúng 33,3 ± 1,5 ms) → điện thoại 120 Hz (S25U) phát theo nhãn: khung lúc 3, lúc 5 nhịp màn = giật nhẹ dù mạng sạch. Học nhịp nguồn
       (≥ 12 khung · 1 ô = 1 nhịp, khung bị bỏ = nhiều ô) rồi đặt nhãn đúng lưới; lưới bám pha + tần số nguồn từ từ (alpha-beta) nên không trôi.
       Khung lệch lưới > min(0,3 ô, 10 ms) → giữ giờ gốc (khung lẻ) · ≥ 4 / 16 khung lệch → nhịp đổi (đổi FPS) → học lại · nghỉ ≥ 1 giây → đặt
       lại lưới · pts lùi → giờ gốc (cbrtc tự theo đồng hồ thật). CHỈ dùng cho đường UDP (cbrtc) — đường TCP / sổ ACK giữ pts gốc.
       Tắt: STREAM_RTC_TS_GRID=0."""
    K1, K2, LEARN = 0.1, 0.005, 12                                # bám pha · bám tần số (alpha-beta: rung ±2,5 ms → ±0,15 ms) · số khoảng cách để học nhịp

    def __init__(self):
        self.p = 0.0; self.g = 0.0; self.lr = None; self.lo = None; self.mc = 0
        self.dts = collections.deque(maxlen=self.LEARN); self.miss = collections.deque(maxlen=16)

    @staticmethod
    def _lim(p):
        return min(0.3 * p, 10_000.0)

    def _learn(self):
        """Nhịp (µs / ô) từ các khoảng cách khung gần đây: lượng tử q (¼ nhỏ nhất) hoặc q/2 (30 FPS trên màn 60 Hz thỉnh thoảng cách 50 ms ·
           24 / 25 FPS: 33 / 50 ms xen kẽ). Khoảng cách "khớp" = bội số nguyên của ô, lệch ≤ _lim. Mọi khoảng khớp q → q · thiếu 1 mà q/2 khớp
           gần hết → q/2 · còn lại q khớp gần hết → q · không thì 0 (nguồn không đều nhịp → giữ giờ gốc)."""
        s = sorted(self.dts); n = len(s); q = s[n // 4]; res = []
        for cand in (q, q / 2.0):
            fit = []
            if cand >= 4_000:
                lim = self._lim(cand)
                for x in s:
                    m = int(round(x / cand))
                    if m >= 1 and abs(x - m * cand) <= lim: fit.append((x, m))
            res.append((len(fit), sum(x for x, _ in fit) / sum(m for _, m in fit) if fit else 0.0))
        (f1, p1), (f2, p2) = res
        if f1 >= n: return p1
        if f2 >= n - 1: return p2
        return p1 if f1 >= n - 1 else 0.0

    def put(self, pts):
        r = int(pts); lr = self.lr; self.lr = r
        if lr is None or r <= lr:                                 # khung đầu / pts lùi (bộ nén bật lại) → giờ gốc, học lại
            self.p = 0.0; self.g = float(r); self.mc = 0; self.dts.clear(); self.miss.clear(); self.lo = r
            return r
        dt = r - lr
        if dt >= 1_000_000:                                       # nghỉ ≥ 1 giây (màn đứng yên) → đặt lại lưới, giữ nhịp đã học
            self.g = float(r); self.mc = 0
            return self._out(r)
        if self.p <= 0:                                           # đang học nhịp → giờ gốc
            if 2_000 <= dt <= 250_000: self.dts.append(dt)
            if len(self.dts) >= self.LEARN:
                p = self._learn()
                if p > 0: self.p = p; self.g = float(r); self.mc = 0; self.miss.clear()
            return self._out(r)
        m = max(1, int(round((r - self.g) / self.p)))
        g = self.g + m * self.p; dev = r - g
        if abs(dev) <= self._lim(self.p):
            self.g = g + self.K1 * dev; self.p += self.K2 * dev / m; self.mc = 0; self.miss.append(0)
            return self._out(int(round(g)))
        self.miss.append(1); self.mc += 1
        if sum(self.miss) >= 4: self.p = 0.0; self.dts.clear(); self.miss.clear()
        self.g = float(r) if self.mc >= 2 else g                  # 1 khung lẻ không kéo lệch lưới · 2 khung lệch liền → bám theo nguồn
        return self._out(r)

    def _out(self, o):
        if self.lo is not None and o <= self.lo: o = self.lo + 1_000
        self.lo = o
        return o


def log(*a):
    try: print(time.strftime("%H:%M:%S"), *a, flush=True)
    except Exception: pass


def load_conf():
    c = {}
    for f in (os.path.join(B, "cloudphone.conf"), os.path.expanduser("~/cloudphone.conf")):
        try:
            for line in open(f, encoding="utf-8-sig"):
                line = line.strip()
                if line and not line.startswith("#") and "=" in line:
                    k, v = line.split("=", 1); c.setdefault(k.strip(), v.strip())
        except FileNotFoundError:
            pass
    return c


C = load_conf()
def may_chinh(c=None):
    c = C if c is None else c
    return str(c.get("MAY_CHINH", "")).strip().lower() in ("1", "true", "yes", "on")
def emu_none(c=None):
    c = C if c is None else c
    return str(c.get("EMU", "")).strip().lower() == "none" or may_chinh(c)
SB = (C.get("SUPABASE_URL") or "").rstrip("/")
KEY = C.get("SUPABASE_SERVICE_KEY") or ""
NODE_ID = C.get("NODE_ID") or socket.gethostname()
PRIMARY = C.get("PRIMARY", "1") == "1"
PORT = int(C.get("STREAM_PORT") or 8189)
WS_PORT = int(C.get("STREAM_WS_PORT") or 8020)
WS_URL = (C.get("STREAM_WS") or "").strip()
RELAY_WSS = (C.get("RELAY_WSS") or "").strip()
RELAY_HOST = (urllib.parse.urlparse(RELAY_WSS).hostname or "").lower() if RELAY_WSS else ""
RELAY_DIRECT = (C.get("RELAY_DIRECT") or "").strip()
RELAY_UDP = (C.get("RELAY_UDP") or "").strip()           # 06/12e: "<VPS>:<cổng>" — vnrelay mở đường frp UDP VPS:cổng → cbrtc (trống = không có)
RELAY_TURN = (C.get("RELAY_TURN") or "").strip()         # 10/12aa: "turn:<VPS>:3478?transport=udp" — đường UDP thật qua VPS (coturn)
RELAY_TURN_KEY = (C.get("RELAY_TURN_KEY") or "").strip()
RELAY_TURN_VPS = (C.get("RELAY_TURN_VPS") or "").strip() # 13/12b · #143: TURN của VPS Datacenter dành riêng cho khách 4G/5G (dù máy chủ đang đi trạm nhà h1)
RELAY_TURN_VPS_KEY = (C.get("RELAY_TURN_VPS_KEY") or "").strip()
RELAY_TURN_TLS = (C.get("RELAY_TURN_TLS") or "").strip() # 14/12a · #144: TURNS (TLS 5349/443) cho 4G/5G bị chặn UDP cổng cao
RELAY_TURN_TLS_KEY = (C.get("RELAY_TURN_TLS_KEY") or "").strip()
CF_TURN_ID = (C.get("CF_TURN_ID") or "").strip()         # 14/12a · #144: Cloudflare Realtime TURN Anycast (mạng 1.1.1.1 tích hợp, 1TB/tháng miễn phí)
CF_TURN_TOKEN = (C.get("CF_TURN_TOKEN") or "").strip()
RTC_TURN = str(C.get("STREAM_RTC_TURN", "1")).strip() != "0"
RTC_CELL_RELAY = str(C.get("STREAM_RTC_CELL_RELAY", "1")).strip().lower() not in ("0", "off", "false", "no")
RTC_AUTO_ESCALATE = str(C.get("STREAM_RTC_ESCALATE", "1")).strip().lower() not in ("0", "off", "false", "no")
def _conf_mt():
    try: return os.path.getmtime(os.path.join(B, "cloudphone.conf"))
    except OSError: return None


_relay = {"t": 0.0, "mt": _conf_mt()}


def relay_now(now=None):
    """30/11a: đọc lại RELAY_WSS / RELAY_DIRECT khi cloudphone.conf đổi (vnrelay.py tự ghi lúc cài / tắt VPS trung chuyển) → KHÔNG phải bật
       lại phát hình. Xem file tối đa 20 giây / lần. Trả (RELAY_WSS, RELAY_HOST, RELAY_DIRECT) đang dùng."""
    global RELAY_WSS, RELAY_HOST, RELAY_DIRECT, RELAY_UDP, RELAY_TURN, RELAY_TURN_KEY, RELAY_TURN_VPS, RELAY_TURN_VPS_KEY, RELAY_TURN_TLS, RELAY_TURN_TLS_KEY, CF_TURN_ID, CF_TURN_TOKEN
    now = time.time() if now is None else now
    if now - _relay["t"] >= 20:
        _relay["t"] = now
        mt = _conf_mt()
        if mt != _relay["mt"]:
            _relay["mt"] = mt
            if mt is not None:
                try: c = load_conf()
                except Exception: c = None
                if c is not None:
                    w, d = (c.get("RELAY_WSS") or "").strip(), (c.get("RELAY_DIRECT") or "").strip()
                    u = (c.get("RELAY_UDP") or "").strip()
                    tu, tk = (c.get("RELAY_TURN") or "").strip(), (c.get("RELAY_TURN_KEY") or "").strip()
                    tv, tvk = (c.get("RELAY_TURN_VPS") or "").strip(), (c.get("RELAY_TURN_VPS_KEY") or "").strip()
                    tt, ttk = (c.get("RELAY_TURN_TLS") or "").strip(), (c.get("RELAY_TURN_TLS_KEY") or "").strip()
                    ci, ct = (c.get("CF_TURN_ID") or "").strip(), (c.get("CF_TURN_TOKEN") or "").strip()
                    if (tt, ttk) != (globals().get("RELAY_TURN_TLS", ""), globals().get("RELAY_TURN_TLS_KEY", "")):
                        RELAY_TURN_TLS, RELAY_TURN_TLS_KEY = tt, ttk
                    if (ci, ct) != (globals().get("CF_TURN_ID", ""), globals().get("CF_TURN_TOKEN", "")):
                        CF_TURN_ID, CF_TURN_TOKEN = ci, ct
                        _CF_TURN_CACHE["t"] = 0.0
                    if u != RELAY_UDP:
                        RELAY_UDP = u
                        log("VPS trung chuyển: đường UDP (WebRTC) qua VPS " + ("BẬT" if u else "TẮT"))
                    if (tu, tk) != (globals().get("RELAY_TURN", ""), globals().get("RELAY_TURN_KEY", "")):
                        RELAY_TURN, RELAY_TURN_KEY = tu, tk
                        th = (tu[5:] if tu.startswith("turn:") else tu).split("?", 1)[0].split(":", 1)[0]
                        log("VPS trung chuyển: TURN " + ("bật " + th if tu else "tắt"))
                    if (tv, tvk) != (globals().get("RELAY_TURN_VPS", ""), globals().get("RELAY_TURN_VPS_KEY", "")):
                        RELAY_TURN_VPS, RELAY_TURN_VPS_KEY = tv, tvk
                        tvh = (tv[5:] if tv.startswith("turn:") else tv).split("?", 1)[0].split(":", 1)[0]
                        log("VPS trung chuyển: TURN VPS (4G/5G) " + ("bật " + tvh if tv else "tắt"))
                    if (w, d) != (RELAY_WSS, RELAY_DIRECT):
                        RELAY_WSS, RELAY_DIRECT = w, d
                        RELAY_HOST = (urllib.parse.urlparse(w).hostname or "").lower() if w else ""
                        log("VPS trung chuyển: cloudphone.conf đổi → " + (f"web / iPhone đi {RELAY_HOST}" if w else "TẮT (khách đi đường cũ)"))
    return RELAY_WSS, RELAY_HOST, RELAY_DIRECT
API_BASE = (C.get("PUBLIC_BASE") or "https://phone.blueroblox.shop").rstrip("/")
ALWAYS_CPU = C.get("STREAM_CPU", "0") == "1"
NVENC_MAX = int(C.get("NVENC_MAX") or 5)
FF_URL = "https://github.com/GyanD/codexffmpeg/releases/download/6.1.1/ffmpeg-6.1.1-essentials_build.zip"   # 6.1: hợp driver NVENC 12.x (GTX 10xx)
FF = next((p for p in (os.path.join(RTC, "ffmpeg.exe"), os.path.join(RTC, "ffmpeg")) if os.path.isfile(p)), None) or ("ffmpeg" if not WIN else os.path.join(RTC, "ffmpeg.exe"))


def ensure_ffmpeg():
    """Tải FFmpeg 6.1.1 (bản chính thức của Gyan trên GitHub) vào rtc\\ffmpeg.exe nếu chưa có."""
    global FF
    if not WIN or (os.path.isfile(os.path.join(RTC, "ffmpeg.exe")) and os.path.isfile(os.path.join(RTC, "ff61.ok"))): return
    import io, zipfile
    try:
        log("tải FFmpeg 6.1.1 (~80MB, 1 lần)…")
        data = urllib.request.urlopen(urllib.request.Request(FF_URL, headers={"User-Agent": "BlueRoblox"}), timeout=600).read()
        z = zipfile.ZipFile(io.BytesIO(data))
        tmp = os.path.join(RTC, "ffmpeg.exe.tmp")
        open(tmp, "wb").write(z.read(next(x for x in z.namelist() if x.endswith("/bin/ffmpeg.exe"))))
        os.replace(tmp, os.path.join(RTC, "ffmpeg.exe")); open(os.path.join(RTC, "ff61.ok"), "w").write("1")
        FF = os.path.join(RTC, "ffmpeg.exe"); log("✓ đã có FFmpeg")
    except Exception as e:
        log("không tải được FFmpeg:", e)


# 28/12c · #114: máy chủ CloudBlue đang chạy driver NVIDIA 466.77 (NVENC API 11.0) — FFmpeg 6.1.1 dựng với NVENC API 12.1 (cần driver ≥ 531)
# nên NVENC chưa từng chạy trên máy chủ (bộ vẽ MuMu thử card báo « card không nén được », quay cửa sổ lùi về x264). FFmpeg 4.4 (04/2021)
# dựng với NVENC API 11.0 (driver ≥ 456.71) → chỉ dùng cho bộ NÉN NVENC; mọi việc khác vẫn FFmpeg 6.1.1. Tắt: STREAM_FF44=0.
FF44_URL = "https://github.com/GyanD/codexffmpeg/releases/download/4.4/ffmpeg-4.4-essentials_build.zip"
FF44 = os.path.join(RTC, "ff44", "ffmpeg.exe")
FF44_ON = str(C.get("STREAM_FF44", "1")).strip().lower() not in ("0", "off", "false", "no")
_FFNV = {"v": None, "legacy": False, "why": "", "retry": 0.0, "lock": threading.Lock()}
_FF_DRV_RX = re.compile(r"api version|nvidia driver|driver does not support", re.I)


def _ff_err(b):
    """Dòng lỗi ffmpeg có ích nhất (dòng nói về driver / nvenc trước, không thì dòng cuối)."""
    t = [x.strip() for x in (b or b"").decode("utf-8", "replace").splitlines() if x.strip()]
    for x in t:
        if _FF_DRV_RX.search(x) or "nvenc" in x.lower(): return x[-160:]
    return t[-1][-160:] if t else ""


def _nv_try(ff):
    """Nén thử 5 khung bằng NVENC → "" = chạy · khác = dòng lỗi."""
    try:
        r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x240:r=30", "-frames:v", "5",
                            "-c:v", "h264_nvenc", "-f", "null", "-"], capture_output=True, timeout=30, creationflags=NOWIN)
        return "" if r.returncode == 0 else (_ff_err(r.stderr) or f"mã {r.returncode}")
    except Exception as e:
        return "thử lỗi " + repr(e)[:100]


def ensure_ff44():
    """Tải FFmpeg 4.4 (bản chính thức của Gyan, ~78MB, 1 lần) vào rtc\\ff44\\ffmpeg.exe. True = có sẵn."""
    if os.path.isfile(FF44) and os.path.isfile(FF44 + ".ok"): return True
    import io, zipfile
    try:
        log("tải FFmpeg 4.4 cho bộ nén NVENC (driver NVIDIA cũ, ~78MB, 1 lần)…")
        data = urllib.request.urlopen(urllib.request.Request(FF44_URL, headers={"User-Agent": "BlueRoblox"}), timeout=900).read()
        z = zipfile.ZipFile(io.BytesIO(data))
        os.makedirs(os.path.dirname(FF44), exist_ok=True)
        tmp = FF44 + ".tmp"
        open(tmp, "wb").write(z.read(next(x for x in z.namelist() if x.endswith("/bin/ffmpeg.exe"))))
        os.replace(tmp, FF44); open(FF44 + ".ok", "w").write("1")
        return True
    except Exception as e:
        log("không tải được FFmpeg 4.4:", e); return False


def nvenc_ff(wait=True):
    """FFmpeg dùng cho bộ nén NVENC: FF (6.1.1) nếu card + driver chạy được, driver cũ → FFmpeg 4.4. Thử 1 lần rồi nhớ
       (lỗi không phải do driver → 10 phút sau thử lại). wait=False: đang thử / đang tải → trả FF ngay (không bắt phiên khách chờ)."""
    if not WIN or ALWAYS_CPU: return FF
    fresh = lambda: _FFNV["v"] is not None and not (_FFNV["retry"] and time.time() >= _FFNV["retry"])
    if fresh(): return _FFNV["v"]
    if not wait:                                           # phiên khách: không bao giờ chờ thử / tải — thử ở luồng nền, lần này dùng bản đang có
        if not _FFNV["lock"].locked(): threading.Thread(target=nvenc_ff, daemon=True, name="nvff").start()
        return _FFNV["v"] or FF
    with _FFNV["lock"]:
        if fresh(): return _FFNV["v"]
        ensure_ffmpeg()
        why = _nv_try(FF); v, legacy, retry = FF, False, 0.0
        if why and FF44_ON and _FF_DRV_RX.search(why):
            if ensure_ff44():
                w44 = _nv_try(FF44)
                if not w44:
                    v, legacy = FF44, True
                    log(f"  NVENC: driver NVIDIA cũ ({why[:90]}) → bộ nén NVENC dùng FFmpeg 4.4")
                    why = ""
                else: why += " · FFmpeg 4.4: " + w44[:80]; retry = time.time() + 600
            else: retry = time.time() + 600
        elif why: retry = time.time() + 600
        if why: log(f"  NVENC không chạy được: {why[:160]}")
        _FFNV.update(v=v, legacy=legacy, why=why, retry=retry)
        return v


ADB = next((p for p in (os.path.join(B, "platform-tools", "adb.exe"),) if os.path.isfile(p)), None) or "adb"
JAR = os.path.join(RTC, "scrcpy-server-v2.4")
JAR_URL = "https://github.com/Genymobile/scrcpy/releases/download/v2.4/scrcpy-server-v2.4"
JAR_DEV = "/data/local/tmp/br-scrcpy-2.4.jar"
CERT, CKEY = os.path.join(RTC, "stream-cert.pem"), os.path.join(RTC, "stream-key.pem")
PHONES_JSON = os.path.join(B, "redroid", "phones.json")

PRESETS = {"eco": (960, 30, 1500), "bal": (1280, 120, 3000), "hd": (1600, 120, 10000), "uhd": (1920, 120, 12000),
           "2k": (2560, 120, 12000)}    # cạnh dài tối đa, FPS, kbps
# 12/12i · #124 (chủ shop 22:08: "chưa đc nét lắm … thêm chế độ nét 2K đi vì bh toàn máy độ phân giải 2K"): mức NÉT 2K ("2k") — cạnh dài tới
#        2560 (máy cloud nâng lên 1440x2560 ra ĐỦ điểm ảnh) · 12000 kbps (trần bộ nén mềm MuMu, như Siêu nét). Đo thật MuMu A15 (OMX.google.h264.encoder):
#        2560x1440 nén được ~18 khung/giây (1920x1080: 30 · 1280x720: 54) → 2K nét nhất nhưng ít khung hơn; máy thật (nén phần cứng) tới
#        REAL_2K_MAXH (S10 1440x3040 đủ điểm ảnh) · REAL_2K_KBPS. Bộ nén từ chối cỡ 2560 → scrcpy tự thử 1920 (downsize_on_error), không lỗi.
#        Web / app gửi 2K dạng {q:"hd", uhd:2} → máy chủ 12/12h hiểu là Siêu nét, máy chủ cũ hơn là Nét (q_pick). Giữ đủ điểm ảnh như Nét.
# 12/12h · #121 (chủ shop 20:34, ảnh khách iPhone: "bấm Nét vẫn mờ mờ … thêm mục Siêu nét, nét kiểu 2K"): web có thêm mức SIÊU NÉT cho ĐIỆN THOẠI
#        (trước chỉ máy PC). uhd = cạnh dài tới 1920 (máy Full HD 1080x1920 ra ĐỦ điểm ảnh — Nét chỉ 1600) · 12000 kbps = trần của bộ nén phần mềm
#        c2.android.avc.encoder (MuMu / Android 12 — quá 12 Mbps bộ nén bỏ cấu hình bitrate) · máy thật tới REAL_UHD_MAXH · REAL_UHD_KBPS.
#        Nét / Siêu nét mà mạng kéo bitrate xuống: GIỮ đủ điểm ảnh tới khi dưới KEEP_RES_KBPS (chỉ bớt khung / giây) — khách chọn nét là muốn nét.
#        Máy cloud 720x1280 phát đủ điểm ảnh vẫn mờ khi phóng to lên màn điện thoại 3x → web mời "Nâng máy lên Full HD" (cpapi /display: wm size
#        + wm density, không khởi động lại) rồi nối lại với HELLO rs=1 (đọc lại cỡ màn hình, bỏ số nhớ 10 phút của device_size).
#        Web gửi Siêu nét của điện thoại dạng {q:"hd", uhd:1} → máy chủ cũ (chưa 12/12h) hiểu là Nét, không lỗi (q_pick).
# 06/12k: Siêu nét (hd) 6000 → 10000 kbps — ảnh chủ shop 20:32: S10 Wi-Fi, Siêu nét đã kịch 6000 kbps mà chữ trong game vẫn nhoè
#        (bộ nén điện thoại chỉ hồ sơ Baseline, 60 khung/giây ăn hết bit). Máy thật Siêu nét còn được cạnh dài REAL_HD_MAXH (1920).
# 06/12j: trần FPS của Cân bằng / Nét = 120 (trước 60) — số khung thật = số NHỎ NHẤT của: FPS máy (gói máy ảo / màn hình máy thật),
#        số khung app khách xin (theo màn hình khách) và bậc mạng (AUTO_TIERS). Máy ảo gói 30 / 60 FPS vẫn 30 / 60 như cũ.
# Chế độ TỰ ĐỘNG: bitrate tự hạ / tự tăng theo tốc độ app nhận thật (ACK). Bitrate thấp → giảm luôn độ nét + khung/giây
# (ít điểm ảnh = ít dữ liệu, máy ảo mã hoá + điện thoại giải mã kịp → hết giật, hết trễ dồn). Mạng khoẻ thì về đủ 1280 · 60 FPS.
AUTO_TIERS = ((300, 480, 15), (450, 640, 20), (800, 854, 24), (1300, 1024, 30), (2000, 1280, 30))      # (dưới kbps, cạnh dài tối đa, FPS tối đa)
def q_pick(j):
    """12/12h · #121: mức nét app / web xin (HELLO / gói đổi chất lượng). {q:"hd", uhd:1} = Siêu nét (web mới, máy chủ cũ coi là Nét).
       Không hợp lệ → None (lúc chào: "auto"; đổi giữa chừng: giữ mức cũ)."""
    q = j.get("q") if isinstance(j, dict) else None
    if q == "hd" and j.get("uhd"):                                   # 12/12i · #124: uhd 2 = Nét 2K
        try: u = int(j.get("uhd") or 0)
        except (TypeError, ValueError): u = 1
        q = "2k" if u >= 2 else "uhd"
    return q if (q in PRESETS or q == "auto") else None


AUTO_CELL_KBPS = 1500                     # app báo đang dùng 4G/5G → bắt đầu nhẹ (1280 · 30 FPS), mạng ổn thì tự tăng sau ~20 giây
# Đường VÒNG qua Cloudflare (WebSocket — web luôn đi đường này, app khi không nối thẳng được) chậm hơn đường thẳng nhiều
# (09/11 đo ~300–600 kbps) → Tự động bắt đầu nhẹ, khỏi 5 giây đầu hình đứng / bỏ khung. Đổi: STREAM_WS_START_KBPS trong conf.
def _int_conf(k, d):
    try: return int(float(str(C.get(k, d)).strip() or d))
    except (TypeError, ValueError): return d
WS_START_KBPS = max(300, _int_conf("STREAM_WS_START_KBPS", 1500))
# Nghẽn → hạ bitrate rồi GIỮ mức đó ≥ RATE_HOLD_MIN giây (nghẽn lại trong 3 phút → giữ gấp đôi, tối đa RATE_HOLD_MAX) mới thử tăng,
# và tăng từng bước nhỏ (×1,15). Trước đây cứ yên 10 giây là tăng ×1,3 → vượt sức đường truyền → nghẽn → hạ → tăng… (log 09/11:
# mỗi ~35 giây 1 vòng, phiên đứt rồi nối lại). Mức đã dò được nhớ 15 phút theo khách + máy + loại đường → nối lại bắt đầu đúng mức.
RATE_HOLD_MIN, RATE_HOLD_MAX, RATE_MEM_S = 40.0, 600.0, 900.0
# 11/11 (kiemlag.py trên 4 máy chủ): đường vòng đổi chất lượng ~110 lần / giờ xem (≈ 30 giây 1 lần), mỗi lần đổi = bật lại bộ nén
# (MuMu: scrcpy trong máy Android) → đứng hình 1–3 giây = "ping thấp mà lag". Nay: 1–2 lần app báo nhận chậm chỉ bỏ tới khung khoá
# (≤ 1 giây), KHÔNG đổi chất lượng; chỉ hạ khi chậm LẶP LẠI (≥ CONG_REPEAT lần trong CONG_WIN giây kể từ lần đổi trước) hoặc máy chủ
# đẩy hình ra không kịp (nghẽn thật); hạ cách nhau > RATE_DOWN_GAP giây; tăng lại khi yên > RATE_UP_GAP giây, bước lớn hơn.
# Đường vòng Cloudflare (trạm HKG + 4G/5G) hay giật ngắn → ngưỡng "app chậm" 700 ms (đường thẳng giữ 350 ms).
LAG_DROP_MS = {"direct": max(150, _int_conf("STREAM_LAG_MS", 350)), "ws": max(150, _int_conf("STREAM_WS_LAG_MS", 700))}
RATE_DOWN_GAP, RATE_UP_GAP, CONG_REPEAT, CONG_WIN = 8.0, 45.0, 3, 20.0
BS_VER = "11/12b"
BS_SUB = "06/12g"                         # 06/12g: 4G mượt — bộ nén scrcpy nhận lệnh TẠI CHỖ (scrcpy-server-cbsec + CbCmd): xin khung khoá "K" ra IDR sau ~20 ms, đổi bitrate "B" không bật lại bộ nén (trước: mỗi lần hạ / tăng mức hoặc mất gói = tắt / bật scrcpy, đứng hình 0,3–1 giây) · 06/12e: đường UDP qua VPS trung chuyển — máy chủ không mở cổng UDP vẫn đi UDP (khách → VPS UDP → frp → cbrtc), báo thêm ứng viên VPS (ưu tiên thấp nhất, nối thẳng được thì vẫn đi thẳng) · 06/12b: đường UDP mượt mạng kém — cbrtc rải gói đều (pacing, hàng đệm 6 khung), web tự chỉnh bộ đệm chống giật 0..150 ms, số liệu admin thêm uq/uqdrop/upace_ms/ujb_t · 06/12a: đường UDP (WebRTC) cho web — cbrtc.exe (pion) đẩy hình RTP/UDP, chạm qua DataChannel, tự về TCP khi UDP không thông · 05/12d: im loa máy chính tuyệt đối (đọc dumpsys audio từng thiết bị ra, giữ loa ở Min, không đụng remote_submix, vòng nền 120s, im trước khi bật tiếng, chặn phím âm lượng) · 05/12c · H: truyền âm thanh Opus về máy khách (0x1D / 0x89 / 0x8A, Android ≥ 11) · 05/12b: MuMu hết "vỡ hình" khi chơi game — khai đúng số khung/giây thật cho bộ nén trong máy (trước: scrcpy khai 60 → bộ nén phần mềm chỉ dùng 1/4–1/2 bitrate) · 04/12b: app chặn chụp màn hết đen cả Android 15 (MuMu 15 không debuggable → daemon cpsu + DisplayControl) · 04/12a: app chặn chụp màn (ngân hàng / ví / game…) không còn ĐEN khi lấy hình thẳng từ Android · 03/12m: sổ đường nối (khách / máy PC cho thuê vào trạm bằng đường nào → thẻ máy chủ trên web admin) · 28/11f: tải tệp từ GitHub thêm chứng chỉ gốc Mozilla (Windows 10 1511 Lite thiếu chứng chỉ) · bản phụ (giữ BS_VER cho capnhat-ngu.ps1 / kiemlag.py): 17/11e dán vào Termux + hết kẹt hình vỡ sau mạng yếu
                                          # · 27/11e ANDROID 9 MƯỢT: hình ≤ 960, khung I thưa, bỏ khung → bật lại bộ nén ngay, khó bỏ khung oan,
                                          #   không dumpsys sau mỗi cú bấm; Thông số có "bộ nén Android ra … khung/s" + bỏ khung vì đâu (máy MuMu không đổi)
                                          # · 21/11a TRẠM TRUNG CHUYỂN máy PC cho thuê (pcrelay.py) — phần máy điện thoại KHÔNG đổi
                                          # · 17/11f không gửi khung thiếu lát (hình vỡ) + máy chủ vừa khởi động lại: khách mở máy nào máy đó lên trước
                                          # · 17/11g máy thức dậy lâu: báo thật cho khách + bật lỗi thì tự "khám máy" ghi vào nhật ký (phần hình không đổi)
                                          # · 17/11a: Android 9 khung khoá dày + tự lấy khung khoá · máy chủ LDPlayer lấy hình thẳng từ Android
                                          # · 13/11b: giữ app chờ khi bật hình lâu + cửa sổ quay lỗi / ra hình đen → lấy hình thẳng từ Android
                                          # · 13/11c: bật sáng màn hình Android mỗi lần khách mở máy (màn tắt = khách thấy MÀN ĐEN)
                                          # · 16/11a: máy tắt / Android chưa lên → tự gọi bật + báo rõ (hết quay mãi "chưa bật được hình")
                                          #           · mạng yếu: khung khoá theo giây thật, đo sức đường truyền, nhớ trần, bắt đầu nhẹ
def _float_conf(k, d):
    try: return float(str(C.get(k, d)).strip() or d)
    except (TypeError, ValueError): return d
# 21/11a — TRẠM TRUNG CHUYỂN MÁY PC CHO THUÊ (pcrelay.py, đợt 2). Máy PC thuê tự nối RA cổng phát hình này rồi chờ; khách mở điều khiển
# máy PC (web / app) cũng nối vào đây → pcrelay ghép 2 kết nối (hình máy PC → khách, chuột phím khách → máy PC). Thiếu file pcrelay.py /
# file lỗi / PC_RELAY=0 trong cloudphone.conf → trạm TẮT, phần máy điện thoại chạy y như cũ.
PCRELAY = None; PCRELAY_ERR = ""
if str(C.get("PC_RELAY", "1")).strip() != "0":
    try:
        if B not in sys.path: sys.path.insert(0, B)
        import pcrelay as PCRELAY
    except Exception as _e:
        PCRELAY = None; PCRELAY_ERR = "thiếu file pcrelay.py" if isinstance(_e, ModuleNotFoundError) else repr(_e)[:200]
else: PCRELAY_ERR = "PC_RELAY=0"
# Android 9 (LDPlayer 9) lấy hình bằng scrcpy: bộ nén trong máy là PHẦN MỀM (OMX.google.h264.encoder) và KHÔNG lặp khung khi màn đứng
# yên → "khung khoá mỗi 1 giây" thật ra là mỗi 60 khung (scrcpy đặt KEY_FRAME_RATE 60): lúc vuốt chỉ ~15–20 khung/giây → 3–4 giây mới
# có 1 khung khoá, màn đứng yên thì KHÔNG bao giờ có. Lỡ bỏ 1 khung (mạng chậm, app báo nhận chậm) là đứng hình tới khung khoá kế →
# khách thấy "vuốt xong 3–4 giây mới lên" (13/11, win1). 13/11a: Android 9 khung khoá mỗi 0,25 giây (= 15 khung) + chờ khung khoá quá
# 1,2 giây thì bật lại bộ nén (khung đầu luôn là khung khoá, hình đúng màn hiện tại) — 27/11e thay bằng cách dưới (khung I đó không phải khoá).
# 27/11e — ANDROID 9 MƯỢT NHƯ 12 / 15. Đo trên máy ảo Android THẬT trong CI (.github/a9-check, scrcpy-server 2.4 + ScrcpyVideo này):
#   Android 9  (OMX.google.h264.encoder — bộ nén duy nhất của LDPlayer 9): khoảng khoá 0,25 lúc cuộn → 6 khung I, chỉ 1 IDR (khung đầu),
#              chỉ 1 có cờ khoá → khung I định kỳ KHÔNG phải khung khoá (AOSP SoftAVCEnc: IDR mặc định mỗi 1000 khung); khung I ~3× khung P.
#              Khung/giây khi cuộn: cỡ 1280 → 10,6–10,9 · cỡ 960 → 14–16,5 · cỡ 800 → 15. Bật lại bộ nén → khung đầu sau ~0,4–0,5 giây.
#   Android 12 (c2.android.avc.encoder — như MuMu): 11 khung I = 11 IDR = 11 có cờ khoá → chờ khung khoá là đúng.
# → Máy Android 9 lỡ bỏ 1 khung (mạng giật, nghẽn) là đứng hình tới khi bật lại bộ nén (cũ: chờ 1,2 giây + khởi động scrcpy) = khách
#   thấy "nhấp xong 2–3 giây mới lên"; khung I dày (0,25) không giúp gì mà làm khung to dồn dập (dễ nghẽn → lại bỏ khung).
# Nay Android 9: khung I thưa (SCRCPY_IFRAME_S_A9 = 5) · bỏ khung → bật lại bộ nén ngay (SCRCPY_KEY_WAIT_S_A9 = 0,2) · khó bỏ khung hơn
# (ngưỡng "app chậm" × STREAM_A9_LAG_MUL = 2, hàng chờ STREAM_A9_QWAIT_S = 0,5 giây) · hình tối đa STREAM_A9_MAXH = 960 (trừ mức Nét;
# 0 = như cũ) → +40–50% khung/giây, khung nhỏ hơn. Máy MuMu (Android 12/15) KHÔNG đổi.
SCR_IFRAME = max(0.1, min(5.0, _float_conf("SCRCPY_IFRAME_S", 1.0)))
SCR_IFRAME_A9 = max(0.1, min(5.0, _float_conf("SCRCPY_IFRAME_S_A9", 5.0)))
KEY_WAIT_S = max(0.0, _float_conf("SCRCPY_KEY_WAIT_S", 0.0))           # 0 = tắt
KEY_WAIT_S_A9 = max(0.0, _float_conf("SCRCPY_KEY_WAIT_S_A9", 0.2))
A9_MAXH = max(0, _int_conf("STREAM_A9_MAXH", 960))                      # cạnh dài tối đa của hình Android 9 (trừ mức Nét) · 0 = theo mức chất lượng
A9_LAG_MUL = max(1.0, min(4.0, _float_conf("STREAM_A9_LAG_MUL", 2.0)))  # Android 9: ngưỡng "app chậm" (bỏ khung) gấp mấy lần máy khác
A9_QWAIT = max(0.15, min(2.0, _float_conf("STREAM_A9_QWAIT_S", 0.5)))   # Android 9: khung chờ gửi quá chừng này giây mới nhảy cóc (máy khác 0,15)
# 27/11f — CBVIDEO: máy chủ hình RIÊNG cho Android 9 (windows/cbvideo.jar · nguồn .github/a9-check/A9Video.java · dựng trong CI a9-check).
# Đo CI (simpleperf, máy ảo Android 9 4 nhân): scrcpy chỉ ~14 khung/giây vì bộ nén OMX tự ĐỌC NGƯỢC hình từ GPU ngay trong luồng nén
# (~70% thời gian luồng nén nằm ở ống goldfish, mã hoá thật ~3%); hình nhỏ hơn không giúp (800 / 640 / 480 đều ~12–16 trên máy 4GB thật).
# cbvideo: màn ảo → ImageReader (đọc hình trong tiến trình riêng) → NV12 → cùng bộ nén bằng ByteBuffer — đọc và nén chạy song song.
# Cùng giao thức scrcpy 2.4 (ScrcpyVideo đọc y nguyên) + 1 byte 'K' qua socket hình = khung IDR NGAY → bỏ khung không còn phải bật lại
# bộ nén (≈ 0,5 giây đứng hình) nên Android 9 dùng lại ngưỡng bỏ khung bình thường (bớt trễ dồn). Lỗi / thiếu file → tự quay về scrcpy.
# Chế độ (STREAM_A9_CBVIDEO): 1 / on (mặc định từ 27/11g — đã kiểm máy thật win8: ra hình, xoay ngang/dọc, 0 bỏ khung, 0 bật lại) = mọi máy
# Android 9 (phiên web ?cbv=0 vẫn dùng scrcpy để so) · test = chỉ phiên ?cbv=1 (như 27/11f) · 0 / off = tắt hẳn.
_cbvm = str(C.get("STREAM_A9_CBVIDEO", "1")).strip().lower()
A9_CBV_MODE = "off" if _cbvm in ("0", "off", "false", "no") else ("on" if _cbvm in ("1", "on", "true", "yes", "auto") else "test")
A9_CBV = A9_CBV_MODE != "off"
CBV_FILE = ("cbvideo.jar", "14e5c5303485ed53823e8e873a31cf13")                        # md5 ghim: file lạ / sai bản không bao giờ chạy trong máy khách
CBV_DEV = "/data/local/tmp/cb-cbvideo-" + CBV_FILE[1][:8] + ".jar"
# 27/11h: bộ nén openh264 riêng (windows/libcbenc-x86_64.so · nguồn .github/a9-check/cbenc.c, openh264 BSD-2 liên kết tĩnh) — cbvideo nén ngay
# trong tiến trình của nó thay OMX.google.h264.encoder (~50–60 ms / khung trên Android 9). Thiếu / lỗi → cbvideo dùng MediaCodec như 27/11g.
CBV_LIB = ("libcbenc-x86_64.so", "198d3f7a1972a3f79abb4db79cd23a85")
CBV_LIB_DEV = "/data/local/tmp/cb-libcbenc-" + CBV_LIB[1][:8] + ".so"
CBV_ENC = str(C.get("STREAM_CBV_ENC", "oh264")).strip().lower()              # oh264 (mặc định) · omx = bộ nén của Android như 27/11g
CBV_THREADS = max(1, min(4, _int_conf("STREAM_CBV_THREADS", 1)))          # số luồng openh264 (1 = ít tranh CPU với app trong máy)
_REPO_RAW_MAIN = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main"
_REPO_RAW_RX = re.compile(r"^https://raw\.githubusercontent\.com/lvhien205hn-eng/cloudblue/([A-Za-z0-9][A-Za-z0-9._-]{0,60})$")
def _norm_repo_raw(v):
    s = str(v or "").strip().rstrip("/")
    return s if _REPO_RAW_RX.fullmatch(s) else _REPO_RAW_MAIN
CBV_RAW = _norm_repo_raw(C.get("REPO_RAW")) + "/windows/"
REAL_FPS_F = os.path.join(B, "logs", "real-fps.json")          # 05/12: cpapi /display ghi FPS mới cho máy thật → mở lại luồng hình ngay
REAL_HZ_MAX = 120                                               # 06/12j: trần số khung máy thật (màn 144 Hz → 120)
REAL_HD_MAXH = max(1280, min(2560, _int_conf("STREAM_REAL_HD_MAXH", 1920)))   # 06/12k: máy thật (bộ nén phần cứng) mức Siêu nét
A9_HD_KBPS = 6000                                                                # 06/12k: Android 9 (nén phần mềm) Siêu nét giữ 6000 như cũ
REAL_UHD_MAXH = max(1280, min(2560, _int_conf("STREAM_REAL_UHD_MAXH", 2560)))   # 12/12h · #121: máy thật (bộ nén phần cứng) mức Siêu nét (uhd) — cạnh dài
REAL_UHD_KBPS = max(3000, min(20000, _int_conf("STREAM_REAL_UHD_KBPS", 16000)))  # … và bitrate trần
KEEP_RES_KBPS = max(0, _int_conf("STREAM_KEEP_RES_KBPS", 800))                   # 12/12h · #121: Nét / Siêu nét giữ đủ điểm ảnh tới khi bitrate dưới mức này (0 = như cũ)
CELL_KEEP_RES_KBPS = max(0, _int_conf("STREAM_CELL_KEEP_RES_KBPS", 2500))        # 13/12b · #142: trên 4G/5G (net="c"), dưới 2500 kbps cho hạ cỡ hình (tránh nén 2K ở 1 Mbps gây treo 0–4 FPS)
CELL_START_KBPS = max(0, _int_conf("STREAM_CELL_START_KBPS", 1500))              # 13/12b · #142: 4G/5G khởi đầu nhẹ 1500 kbps (cả Nét / Siêu nét / 2K; 0 = tắt)
RTC_INIT_KBPS = max(0, _int_conf("STREAM_RTC_INIT_KBPS", 1500))                  # 13/12b · #142: khởi đầu nhẹ lúc đang chờ nối đường UDP (hết nổ 20 Mbps qua TCP; 0 = tắt)
RTC_TCP_WAIT_S = max(0.0, min(10.0, _float_conf("STREAM_RTC_TCP_WAIT_S", 4.0)))  # 13/12b · #142: tối đa 4 giây chờ UDP chỉ gửi khung khoá đầu qua TCP (tránh dội ping TCP > 2000 ms; 0 = tắt)
REAL_2K_MAXH = max(1280, min(3200, _int_conf("STREAM_REAL_2K_MAXH", 3200)))     # 12/12i · #124: máy thật mức Nét 2K — cạnh dài (S10 1440x3040 đủ điểm ảnh)
REAL_2K_KBPS = max(3000, min(20000, _int_conf("STREAM_REAL_2K_KBPS", 20000)))   # … và bitrate trần
_REAL_HZ = {}                                                   # 06/12j: serial máy thật → (tần số quét màn hình, lúc đo)
CBV_API = (C.get("REPO_API") or "https://api.github.com/repos/lvhien205hn-eng/cloudblue/contents").rstrip("/") + "/windows/"
CBV_STATS = max(0, _int_conf("STREAM_CBV_STATS_S", 5))                  # cbvideo báo thống kê mỗi chừng này giây → Thông số web (nhật ký chỉ ghi 10 phút / lần)
CBV_KEY_GAP = 0.25                                                       # xin khung khoá tối đa 4 lần / giây
CBV_KEY_MAX_S = 2.5                                                      # xin rồi mà quá chừng này giây chưa có khung khoá → bật lại bộ nén như cũ
CBV_BAD_S = 1800                                                         # cbvideo lỗi ở 1 máy → máy đó dùng scrcpy 30 phút
# 04/12 — APP CHẶN CHỤP MÀN BỊ ĐEN. Hình lấy THẲNG từ Android (mọi máy MuMu ở máy chủ Windows 10 bản cũ — không quay được cửa sổ — và
# máy nào quay cửa sổ lỗi): scrcpy-server 2.4 tạo màn ảo KHÔNG bảo mật từ Android 11 (quyền shell không được tạo màn ảo bảo mật) → mọi
# cửa sổ FLAG_SECURE (app ngân hàng, ví, nhiều game / app chat, ô mật khẩu…) hiện ĐEN trên web dù trong máy vẫn chạy bình thường.
# Đo trong CI sec-check (máy ảo Android thật + app thử màn đỏ có FLAG_SECURE): cách cũ → ĐEN ở cả Android 12 lẫn 15.
#   · Android 11–13 (MuMu 12): SurfaceFlinger chỉ cho uid system (1000) tạo màn ảo bảo mật → máy có root (su -c · su 0 sh -c · adb root):
#     chạy scrcpy-server 2.4 + bản vá cbsec (windows/scrcpy-server-cbsec · nguồn .github/sec-check/scrcpy) bằng uid 1000 qua cpsu-su
#     (windows/cpsu-su-x86_64 — đã là root thì đổi sang uid 1000 rồi chạy lệnh) → CI: THẤY app (cả khi xoay màn). Bản vá chỉ đổi đúng chỗ
#     chọn "màn ảo bảo mật"; giao thức y nguyên. Không root / không cho → như cũ; lỗi → máy đó dùng cách cũ SEC_BAD_S.
#   · 04/12b — Android 14+ (MuMu 15): bản 04/12a bật disable_secure_windows nhưng MuMu 15 KHÔNG debuggable (ro.debuggable=0, đo trên MuMu
#     thật) → Android bỏ qua → app (VD ExpressVPN bấm Sign in) vẫn ĐEN. Nay: bản vá cbsec tạo màn ảo bảo mật bằng DisplayControl +
#     SurfaceControl.Transaction (Android 14+), chạy bằng uid 1000 như Android 12. MuMu 15 không có su cho adb (KernelSU) nhưng "adb root"
#     chạy được → máy chủ bật daemon cpsu (cùng daemon "Root theo app" của phonectl, /data/adb/cpsu — KHÔNG cài su cho app, danh sách app
#     được root giữ nguyên) bằng adb root 1 lần / lần máy khởi động, thoát nhóm tiến trình của adbd rồi adb unroot → lệnh THƯỜNG chạy uid
#     1000 qua daemon (cpsu cho uid shell). Máy Android 12 không có su cho adb cũng đi đường này. Đo: CI API 31/32/34/35 + MuMu 15 thật.
#     Mỗi máy chủ báo lên web (cloud_nodes.stream.sec): bao nhiêu máy đang chạy màn ảo bảo mật, bao nhiêu máy chưa được + vì sao.
# Tắt: STREAM_SECURE=0 trong cloudphone.conf · chỉ tắt phần adb root (MuMu 15): STREAM_SECURE_ADBROOT=0.
SEC_ON = str(C.get("STREAM_SECURE", "1")).strip().lower() not in ("0", "off", "false", "no")
SEC_ADBROOT = str(C.get("STREAM_SECURE_ADBROOT", "1")).strip().lower() not in ("0", "off", "false", "no")
# 06/12g · LỆNH TẠI CHỖ (CbCmd): scrcpy-server-cbsec nhận lệnh ngược trên socket hình — "K" khung khoá ngay, "B"+int32 đổi bitrate — không phải tắt / bật lại bộ nén
#   (mỗi lần ~0,3–1 giây đứng hình; mạng 4G dao động → hạ / tăng mức + xin khung khoá liên tục = "lag kinh khủng"). Máy lấy hình bằng scrcpy
#   (không phải điện thoại thật) dùng bản cbsec cả khi KHÔNG chạy màn ảo bảo mật (quyền shell → chạy y như scrcpy gốc + nhận lệnh).
#   Bản cbsec không ra hình ở máy nào → máy đó về scrcpy gốc 6 giờ. Tắt: STREAM_CMD=0 trong cloudphone.conf.
STREAM_CMD = (C.get("STREAM_CMD") or "1").strip().lower() not in ("0", "off", "false", "no")
CMD_BAD_S = 6 * 3600
# 22/12f · 4G/5G — BỘ NÉN TRONG MÁY ẢO PHÁT VƯỢT MỨC ĐẶT (cùng cách máy thật 21/12r9 · 21/12r10). Quét nhật ký 18 máy chủ 22/12: 425 lần đường UDP
#   sập về TCP, ngay trước lúc sập cbrtc gửi THẬT trung vị 1,5 lần mức đặt (mức ≤ 800 kbps ~2 lần; S25U 4G: đặt 541 → ra 1,7–2,6 Mbps). Bộ nén
#   phần mềm c2.android.avc.encoder chia bit theo số khung KHAI mà MuMu ra nhiều khung hơn số đã xin, cộng khung khoá to → bộ điều mức "hạ" mà
#   đường 4G vẫn nghẽn → app kẹt giải mã → về TCP (rồi chờ 15 giây – 5 phút mới thử lại UDP). Nay phiên 4G/5G (và điện thoại không báo loại mạng):
#   đo lượng hình THẬT bộ nén ra mỗi OVER_WIN giây (bỏ khung khoá + gói to nhất) → bù mức gửi xuống bộ nén bằng lệnh B tại chỗ cho khớp mức phiên
#   xin (mức danh nghĩa + bộ điều mức giữ nguyên) · lúc xin khung khoá hạ mức còn KEY_DIP trong ~1 khung cho khung khoá nhỏ lại.
#   Wi-Fi / máy tính / Android 9 / ô xem trước như cũ. Tắt: STREAM_CLOUD_OVER=0 · STREAM_KEY_DIP=0.
OVER_ON = str(C.get("STREAM_CLOUD_OVER", "1")).strip().lower() not in ("0", "off", "false", "no")
OVER_WIN, OVER_MIN_K, OVER_PK = 0.5, 250, 6        # cửa sổ đo (giây) · dưới mức này không bù · số gói tối thiểu / cửa sổ (ít hơn = màn gần như đứng yên)
OVER_LO, OVER_LO0, OVER_MEM_S = 0.35, 0.6, 6 * 3600   # hệ số thấp nhất lúc chạy (MuMu ra tới ~3 lần số khung xin) · lúc bật bộ nén · nhớ theo máy 6 giờ
KEY_DIP = max(0.0, min(1.0, _float_conf("STREAM_KEY_DIP", 0.4)))
KEY_DIP_MAX_S = 0.4                                                      # chừng này giây chưa thấy khung khoá → trả lại mức cũ
DIMS_LAG_S = max(0.0, _float_conf("STREAM_DIMS_LAG_S", 20.0))      # 06/12g: hạ vì nghẽn → giữ cỡ hình, đổi cỡ sau 20 giây nếu mạng vẫn yếu
# 22/12c · 4G/5G đi UDP mà bitrate thấp (< 2500, CELL_KEEP_RES_KBPS) thì cỡ hình theo bậc AUTO_TIERS; leo từ đáy 180 → 2500 kbps qua 5 bậc =
#   bật lại bộ nén 5 lần trong ~30 giây (S25U 4G 22/12 20:04–20:21: mỗi lượt UDP lên 272x480 → 352x624 → 480x848 rồi đứng hình > 3 giây → về TCP,
#   5 lượt liền). Nay TĂNG mà cần đổi cỡ → tăng bitrate TẠI CHỖ ngay, giữ cỡ; DIMS_UP_LAG_S giây sau mới bật lại 1 lần ở cỡ đúng. Tắt: =0.
DIMS_UP_LAG_S = max(0.0, _float_conf("STREAM_DIMS_UP_LAG_S", 15.0))
RTC_IDLE_KEY_S = max(0.0, _float_conf("STREAM_RTC_IDLE_KEY_S", 0.0))   # 06/12g: TẮT mặc định — đo S10 thật: màn đứng yên Samsung không ra khung nên lệnh K chỉ biến lần chạm sau thành khung khoá ~300 KB (dồn gói, 4G lag); app / web nay dùng số "la" nên không cần giữ ≥ 1 khung/giây
RTC_VUI = _int_conf("STREAM_RTC_VUI", 1) != 0                              # 06/12g: khung khoá đi UDP → SPS khai "không xếp lại khung" (bộ giải mã Android xuất khung ngay)
CMD_DIE_S = 5.0                                    # 06/12g: bộ nén (bản cbsec) dừng trong 5 giây sau lệnh K / B → máy đó về scrcpy gốc CMD_BAD_S
SEC_FILE = ("scrcpy-server-cbsec", "77e883ba28065b40d971efd278cf8040")                                # md5 ghim: file lạ / sai bản không bao giờ chạy trong máy khách
SEC_DEV = "/data/local/tmp/cb-scrsec-" + SEC_FILE[1][:8] + ".jar"
SU_FILE = ("cpsu-su-x86_64", "510c22af304ad95f6e733da4d60ce250")              # cùng file + md5 với phonectl (CPSU_FILES["su"])
SU_DEV = "/data/local/tmp/cb-su-" + SU_FILE[1][:8]
CPSU_FILE = ("cpsu-x86_64", "4841f76b387938f1762486376b6ac8a2")               # daemon cpsu — cùng file + md5 với phonectl (CPSU_FILES["cpsu"])
CPSU_TMP = "/data/local/tmp/cb-cpsu-" + CPSU_FILE[1][:8]
CPSU_DIR_DEV = "/data/adb/cpsu"                                          # = phonectl CPSU_DEV (Root theo app dùng chung daemon này)
SEC_ROOTS = ("su -c", "su 0 sh -c", "")                                    # su kiểu MuMu / Magisk / cpsu · su kiểu AOSP · "" = lệnh thường (daemon cpsu / adb root)
SEC_RECHECK_S = 1800                                                     # hỏi lại root / Android của 1 máy sau chừng này giây
SEC_BAD_S = 3600                                                         # cách mới lỗi ở 1 máy → máy đó dùng cách cũ 1 giờ (04/12a: 6 giờ)
SEC_DAEMON_S = 1800                                                      # adb root để bật daemon cpsu: mỗi máy tối đa 1 lần / 30 phút
SEC_FILES = (SEC_FILE, SU_FILE, CPSU_FILE)                               # tải về máy chủ (rtc\), md5 ghim
# 16/11 — MẠNG YẾU VẪN MƯỢT. Máy lấy hình bằng scrcpy (Android 12/15): scrcpy 2.4 đặt KEY_FRAME_RATE = 60 nên bộ nén trong máy ĐẾM KHUNG
# — "khung khoá mỗi 1 giây" thật ra là mỗi 60 khung: phát 30 khung/giây → 2 giây, 20 khung/giây (mạng yếu) → 3 giây, màn đứng yên
# (lặp 10 khung/giây) → 6 giây. Mạng khách giật 1 nhịp = máy chủ bỏ khung tới khung khoá kế = ĐỨNG HÌNH 2–6 giây. Nay khoảng khung khoá
# tính theo khung/giây THẬT đang phát → khung khoá mỗi SCRCPY_KEY_EVERY_S giây (1) → hồi hình ≤ ~1 giây. 0 = như cũ.
# Bộ nén của máy nào không nhận kiểu này (scrcpy chết khi chưa ra khung nào) → máy đó tự quay về kiểu cũ 6 giờ.
SCR_KEY_S = max(0.0, min(5.0, _float_conf("SCRCPY_KEY_EVERY_S", 1.0)))
LOW_KEY_KBPS = _int_conf("STREAM_LOW_KEY_KBPS", 450)        # dưới mức này khung khoá thưa gấp đôi (mỗi khung khoá ăn gần hết 1 giây dữ liệu → hình khựng từng giây)
# 10/12a — 4G/5G: KHUNG KHOÁ THƯA TRÊN ĐƯỜNG UDP. Khung khoá to gấp ~9 lần khung thường (máy thật S10: ~300 KB) → đường 4G hẹp phải
# xếp hàng cả khung → hình khựng ~50–250 ms đúng mỗi lần có khung khoá (mỗi 1 giây). Đo Chrome thật (đường 4,5 Mbps, 3000 kbps, 60 giây):
# khung khoá mỗi 1 giây → 50 lần khựng > 50 ms + 6 lần đứng > 100 ms; mỗi 10 giây → 5 lần + 0. Khung khoá đều đặn nay chỉ còn là
# phòng hờ: mất gói / bỏ khung đều đã xin khung IDR NGAY bằng lệnh K (PLI của trình duyệt · _dropx · chờ khung khoá). Nên phiên
# đi đường UDP (HELLO rtc) + bộ nén của máy đã báo hiểu lệnh K ("CBCMD on") → khung khoá đều đặn mỗi RTC_KEY_S giây (trần 5 như cũ).
# Máy chưa báo hiểu lệnh K / Android 9 / ô xem trước → như cũ. Tắt: STREAM_RTC_KEY_S=0 (hoặc ≤ SCRCPY_KEY_EVERY_S).
# 10/12aa: đo 4G, khung khoá 4 giây vẫn khựng đều mỗi 4 giây; mất gói / bỏ khung đã xin IDR ngay bằng lệnh K.
RTC_KEY_S = max(0.0, min(30.0, _float_conf("STREAM_RTC_KEY_S", 15.0)))
RTC_KEY_S_PC = max(0.0, min(30.0, _float_conf("STREAM_RTC_KEY_S_PC", 4.0)))     # 10/12aa: app PC dùng aiortc, phục hồi mất gói kém hơn libwebrtc → giữ 4 giây
# 22/12d · 4G/5G ĐỨNG HÌNH UDP — lịch thưa 15 giây ở trên CHƯA BAO GIỜ có tác dụng ở cloud phone: ScrcpyVideo kẹp cứng ≤ 5 giây (đo web PC 22/12 trên
#   "Máy fix 4gb": 13 khung khoá / 40 giây dù trình duyệt không xin lần nào — khai 18 khung mà máy ra 30 → ~3 giây 1 khung khoá to) + máy chủ vừa
#   khởi động lại chưa kịp nhớ máy hiểu lệnh K → cả phiên 1 giây. Cùng gốc lỗi máy thật 21/12r10 (#54). Nay: trần 30 giây thật · tin ngay khi
#   máy có bản cbsec (cmd_jar_ok) · bộ nén không có lệnh K → vẫn 1 giây · app xin khung khoá → lệnh K tại chỗ (_ask_key, trước: bật lại cả
#   bộ nén) · PLI dồn dập cách nhau ≥ RTC_PLI_GAP giây (khung khoá trước còn trên đường mà xin tiếp → dồn thêm vào sóng yếu → mất gói tiếp).
RTC_PLI_GAP = 0.6                                                        # 2 lần trình duyệt / app xin khung khoá (PLI) cách nhau ít nhất chừng này giây
TCP_KEY_S = max(0.0, min(10.0, _float_conf("STREAM_TCP_KEY_S", 3.0)))           # 10/12aa: đường TCP khi bộ nén hiểu lệnh K → khung khoá mỗi 3 giây (trần 10)
# 05/12b — BỘ NÉN TRONG MÁY THIẾU BIT = "VỠ HÌNH" KHI CHƠI GAME TRÊN MuMu (khách gửi ảnh Roblox 05/12: khối nhoè, bóng hình cũ, chữ vẫn nét).
# scrcpy 2.4 LUÔN khai KEY_FRAME_RATE = 60 cho bộ nén ("không ảnh hưởng FPS thật") — đúng với bộ nén phần cứng, SAI với bộ nén PHẦN MỀM
# c2.android.avc.encoder (bộ nén mặc định của MuMu 12 / 15): nó chia bitrate theo SỐ KHUNG KHAI BÁO, mỗi khung = bitrate / 60.
# Đo CI (.github/a9-check/test_rate.py, máy ảo Android 15, cùng 1500 kbps): khung P ~3 KB khi khai 60 · 5,7 KB khai 30 · 10,9 KB khai 15;
# khoảng khung khoá = i-frame-interval × số khung khai. Máy ảo bận (game) chỉ ra 15–30 khung/giây → khách chỉ nhận 1/4–1/2 bitrate.
# Nay (chỉ máy ảo, không đụng máy thật / Android 9 / ô xem trước): khai frame-rate = số khung bộ nén ra THẬT lúc màn chuyển động
# (đo mỗi 4 giây, nhớ theo máy 30 phút; chưa đo → DECL_DEF), khoảng khung khoá tính theo số khung khai (vẫn ~SCR_KEY_S giây). Lệch
# ≥ DECL_RATIO lần, ≥ 5 khung, 3 lần đo liền (~12 giây) → bật lại bộ nén 1 lần với số mới (cách nhau ≥ DECL_GAP giây). Máy nào scrcpy
# không chạy được khi khai → tự về cách cũ 6 giờ. Tắt: STREAM_DECL_FPS=0 · số khai khi chưa đo: STREAM_DECL_DEF.
DECL_ON = str(C.get("STREAM_DECL_FPS", "1")).strip() != "0"
DECL_DEF = max(10, min(60, _int_conf("STREAM_DECL_DEF", 30)))
DECL_MIN = 10                             # không khai dưới 10 (màn đứng yên scrcpy vẫn lặp ~10 khung/giây)
DECL_MOVE = 12.0                          # lần đo có ≥ chừng này khung/giây mới tính là "màn đang chuyển động"
DECL_RATIO, DECL_HITS, DECL_GAP, DECL_MEM_S = 1.5, 3, 90.0, 1800.0
_DECL_MEM = {}                            # "127.0.0.1:cổng" → [số khung/giây lúc chuyển động (trung bình trượt), lúc đo]
_DECL_BAD = {}                            # "127.0.0.1:cổng" → tới lúc nào thôi khai (scrcpy không ra hình khi khai frame-rate)
def decl_fps(serial, fps, now=None):
    """05/12b: số khung/giây KHAI cho bộ nén scrcpy của máy `serial` (xin `fps`). 0 = không khai (scrcpy khai 60 như cũ)."""
    now = time.time() if now is None else now
    if not DECL_ON or now < _DECL_BAD.get(serial, 0): return 0
    m = _DECL_MEM.get(serial)
    est = m[0] if m and now - m[1] < DECL_MEM_S else DECL_DEF
    try: top = int(fps or 60)
    except (TypeError, ValueError): top = 60
    return int(max(DECL_MIN, min(max(DECL_MIN, top), round(est))))
def decl_learn(serial, got, now=None):
    """05/12b: ghi số khung/giây bộ nén ra lúc màn chuyển động (trung bình trượt) → lần bật bộ nén sau khai đúng. → trung bình mới."""
    now = time.time() if now is None else now
    m = _DECL_MEM.get(serial)
    v = float(got) if not m or now - m[1] >= DECL_MEM_S else m[0] * 0.7 + float(got) * 0.3
    if len(_DECL_MEM) > 4000: _DECL_MEM.clear()
    _DECL_MEM[serial] = [v, now]
    return v
def key_base_s(sess):
    """10/12aa: khung khoá đều đặn mỗi mấy giây cho phiên này (khi bộ nén đã báo hiểu lệnh K): web UDP → RTC_KEY_S · PC UDP → RTC_KEY_S_PC · TCP → TCP_KEY_S."""
    if getattr(sess, "is_preview", False): return SCR_KEY_S
    if _CMD_SAID.get(getattr(sess, "serial", ""), 0.0) <= 0 and not cmd_jar_ok(getattr(sess, "serial", "")): return SCR_KEY_S     # 22/12d: có bản cbsec → tin ngay
    hub = globals().get("RTC_HUB")
    if getattr(sess, "want_rtc", False) and hub is not None and getattr(hub, "ready", False):
        pc = str((getattr(sess, "hello", None) or {}).get("client") or "") == "pc"
        ks = RTC_KEY_S_PC if pc else RTC_KEY_S
        if ks > SCR_KEY_S: return ks
    return TCP_KEY_S if TCP_KEY_S > SCR_KEY_S else SCR_KEY_S


def key_every(kbps):
    """Hệ số khoảng khung khoá theo bitrate: 1 (bình thường) · 2 khi bitrate rất thấp."""
    return 2.0 if 0 < int(kbps or 0) < LOW_KEY_KBPS else 1.0
# 05/12c · H — TRUYỀN ÂM THANH VỀ MÁY KHÁCH (Opus qua scrcpy-server 2.4, Android ≥ 11).
# Khách gửi HELLO "audio":1 → máy chủ chạy ScrcpyAudio riêng (audio_source=output, opus 64 kbps), gửi AUDIO_INFO (0x89) + AUDIO (0x8A).
# Khách tắt tiếng ở phía mình → gửi AUDIO_CTL (0x1D, 0) → máy chủ thôi GỬI nhưng vẫn giữ bắt tiếng để loa máy im. Tắt: STREAM_AUDIO=0.
AUDIO_ON = str(C.get("STREAM_AUDIO", "1")).strip().lower() not in ("0", "off", "false", "no")
AUDIO_BITRATE = max(16000, min(256000, _int_conf("STREAM_AUDIO_BITRATE", 64000)))
AUDIO_QMAX = 25                           # ≤ 25 gói ≈ 0,5 giây — đầy thì bỏ gói CŨ nhất (không làm chậm hình)
AUDIO_VOL_TOP = 15                        # mức tối đa STREAM_MUSIC dự phòng (máy không báo "in range [0..N]")
AUDIO_RETRY_MAX = 3                       # tối đa 3 lần thử lại / 10 phút rồi báo off (không làm hỏng luồng hình)
AUDIO_RETRY_WIN = 600.0
AUDIO_CODEC_OPUS = 0x6F707573             # "opus" (scrcpy-server 2.4)
AUDIO_DEFAULT_HEAD = b"OpusHead\x01\x02\x38\x01\x80\xbb\x00\x00\x00\x00\x00"   # 48 kHz stereo, pre-skip 312
# 05/12d — IM LOA MÁY CHÍNH TUYỆT ĐỐI (MuMu, LDPlayer, máy thật — chạy trên MỌI máy chủ).
# Android giữ âm lượng riêng theo thiết bị ra: loa (speaker / earpiece / mọi thiết bị không phải remote_submix) luôn ở Min của luồng;
# remote_submix (đường bắt tiếng) để tối đa khi đang bắt. Tắt: STREAM_IM_LOA=0 trong cloudphone.conf.
IM_LOA = str(C.get("STREAM_IM_LOA", "1")).strip().lower() not in ("0", "off", "false", "no")
SILENCE_EVERY = 120                       # giây giữa 2 lượt quét im loa mọi máy đang cắm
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
VOL_KEYCODES = (24, 25, 164)              # KEYCODE_VOLUME_UP, KEYCODE_VOLUME_DOWN, KEYCODE_VOLUME_MUTE
VOL_CMDS = ("volup", "voldown")
# 16/11c — HÌNH SẠCH KHI LƯỚT (máy chủ nén bằng ffmpeg: NVENC / x264). Đo trên video cuộn trang web 540x960 · 30 khung · 1500 kbps
# (SSIM lúc cuộn, 1 = y hệt gốc): x264 ultrafast (cũ) 0,938 · khung xấu nhất 0,870 → superfast 0,962 · xấu nhất 0,929 — CÙNG cỡ khung,
# cùng độ trễ (CPU +36%, ~3 ms/khung). Khung khoá 2 giây / bộ đệm to hơn còn đẹp thêm (0,975) nhưng thử mạng giật: đứng hình nhiều
# và lâu hơn → GIỮ như cũ (đổi được bằng conf nếu muốn thử).
KEY_S = max(0.5, min(5.0, _float_conf("STREAM_KEY_S", 1.0)))          # khung khoá mỗi KEY_S giây (như cũ: 1)
VBV_S = max(0.0, min(1.0, _float_conf("STREAM_VBV_S", 0.0)))          # bộ đệm bitrate (giây) · 0 = công thức cũ (~6 khung)
X264_PRESET = str(C.get("STREAM_X264_PRESET") or "superfast").strip() or "superfast"   # trước ultrafast (không lọc khối → vỡ ô khi lướt)
if X264_PRESET not in ("ultrafast", "superfast", "veryfast", "faster", "fast", "medium"): X264_PRESET = "superfast"
NVENC_PRESET = str(C.get("NVENC_PRESET") or "p4").strip().lower() or "p4"              # trước p1; ffmpeg / card không nhận → tự về p1
if not re.fullmatch(r"p[1-7]", NVENC_PRESET): NVENC_PRESET = "p4"
_KF_LEGACY = {}                           # "127.0.0.1:cổng" → tới lúc nào máy đó dùng lại khoảng khung khoá kiểu cũ
MIN_KBPS = max(120, _int_conf("STREAM_MIN_KBPS", 180))      # mức thấp nhất của Tự động (trước 16/11: 250)
START_MIN_KBPS = max(MIN_KBPS + 120, _int_conf("STREAM_START_MIN_KBPS", 700))   # 06/12g: gợi ý tốc độ của app thấp → bắt đầu KHÔNG dưới mức này (854 · 24 FPS)
# (06/12: Android 4G sóng yếu báo ~400–500 kbps → trước bắt đầu 300 kbps = 480 · 15 FPS mờ + giật, rồi leo dần qua 4–5 lần bật lại bộ nén)
DL_HINT_MAX = 2500                        # app / web báo tốc độ tải ước lượng (kbps) dưới mức này → bắt đầu ~60% tốc độ đó (chỉ để BẮT ĐẦU nhẹ)
CELL_LAG_MS = max(150, _int_conf("STREAM_CELL_LAG_MS", 500))   # khách dùng 4G/5G: ngưỡng "app chậm" tối thiểu (4G hay giật ngắn)
# Trần vừa đo: hạ vì nghẽn ở mức X → trong CEIL_S giây không thử tăng quá 0,9·X (hết vòng tăng → nghẽn → hạ mỗi 1–2 phút); thử lại rồi
# nghẽn tiếp → giữ trần gấp đôi (tối đa CEIL_MAX_S). Khách mạng yếu THƯỜNG XUYÊN (đã hạ ≥ 2 lần) → nhớ mức RATE_MEM_LONG_S (6 giờ)
# thay vì 15 phút: lần mở sau bắt đầu đúng mức, khỏi 3 lần đứng hình đầu phiên.
CEIL_S, CEIL_MAX_S = 600.0, 3600.0
RATE_MEM_LONG_S = max(RATE_MEM_S, _float_conf("RATE_MEM_LONG_MIN", 360.0) * 60)
# 17/11e — HẾT KẸT HÌNH VỠ Ô SAU KHI MẠNG YẾU (ticket 17/11: app Android, "Mạng yếu — đã giảm nét", hạ FPS + khởi động lại máy vẫn vỡ ô).
# Mạng khách giật vài lần → hạ dần tới mức rất thấp (180–300 kbps: hình 272x480 phóng to = vỡ ô) + nhớ mức đó tới 6 GIỜ + nhớ "trần" tới
# 1 giờ + cứ có 1 lần app nhận chậm là không được tăng → mạng đã khoẻ lại vẫn kẹt ở mức thấp; khởi động lại máy / đổi FPS / đổi máy
# (mức nhớ theo KHÁCH) đều nạp lại đúng mức thấp đó. Nay: (1) mức nhớ cũ hơn RATE_FRESH_S giây → phiên mới bắt đầu ≥ RATE_FRESH_KBPS và
# KHÔNG giữ trần / thời gian giữ cũ (mạng còn yếu thật thì vài giây sau tự hạ lại) · (2) khách TỰ chọn chất lượng → bỏ mức đã nhớ, dò lại
# từ đầu · (3) yên CEIL_CALM_S giây không phải hạ → bỏ trần cũ + thời gian giữ, được thử tăng · (4) mạng 4G hay giật lẻ: ≤ 1 lần chậm
# trong 90 giây vẫn tính là yên để tăng.
RATE_FRESH_S = max(30.0, _float_conf("RATE_FRESH_S", 180.0))
RATE_FRESH_KBPS = max(300, _int_conf("RATE_FRESH_KBPS", 700))
CEIL_CALM_S = max(60.0, _float_conf("CEIL_CALM_S", 180.0))
# 17/11e — DÁN CHỮ VÀO TERMUX: dán = đặt bộ nhớ copy của máy + phím PASTE. Termux (dòng lệnh) BỎ QUA phím PASTE → khách bấm "Dán chữ"
# mà Termux đứng im (ticket 17/11). App đang mở là Termux → đặt bộ nhớ copy rồi bấm Ctrl+Alt+V = phím tắt dán của chính Termux (dán
# thật: giữ chữ có dấu, nhiều dòng, bracketed paste). Tắt: PASTE_TERMUX=0. Thêm app khác dán bằng Ctrl+Alt+V: PASTE_CTRL_ALT_V=gói1,gói2
PASTE_TERMUX = str(C.get("PASTE_TERMUX", "1")).strip() != "0"
PASTE_CAV_PKGS = tuple(p.strip() for p in ("com.termux," + str(C.get("PASTE_CTRL_ALT_V") or "")).split(",") if p.strip())
_FG_RE = re.compile(r"\bu\d+\s+([A-Za-z][\w.]*)/")
# 12/12f · #119 (video khách 19:25: gõ CÓ DẤU vào ô chat của game WEB mở trong Chrome của máy → chữ có dấu biến mất, chữ không dấu vẫn vào).
#   Chữ ngoài ASCII (tiếng Việt, Trung, Thái, Nga…) không gõ được bằng phím → đi đường dán: đặt bộ nhớ copy + phím PASTE. Chrome / WebView
#   (mọi trình duyệt nhân Chromium + app nhúng trang web) và Firefox BỎ QUA phím PASTE → "ô", "à" mất. Nay đọc ô đang nhận chữ (dumpsys
#   input_method: kết nối org.chromium… / org.mozilla…) hoặc app đang mở là trình duyệt → đặt bộ nhớ copy, chờ app thấy bộ nhớ mới, rồi bấm
#   Ctrl+V (trình duyệt dán thật). App thường (EditText) vẫn dùng phím PASTE như cũ. Tắt: PASTE_CTRL_V=0 · thêm app dán bằng Ctrl+V: PASTE_CV_PKGS=gói1,gói2
PASTE_CV = str(C.get("PASTE_CTRL_V", "1")).strip().lower() not in ("0", "off", "false", "no")
PASTE_CV_PKGS = tuple(p.strip() for p in (
    "com.android.chrome,com.chrome.,org.chromium.,com.google.android.apps.chrome,com.microsoft.emmx,com.brave.browser,com.opera.,"
    "com.sec.android.app.sbrowser,com.coccoc.,com.vivaldi.,com.kiwibrowser.,com.UCMobile,com.uc.browser,com.yandex.browser,"
    "com.mi.globalbrowser,com.android.browser,com.duckduckgo.mobile.android,com.huawei.browser,com.heytap.browser,com.vivo.browser,"
    "mark.via,org.mozilla.," + str(C.get("PASTE_CV_PKGS") or "")).split(",") if p.strip())
_IC_RE = re.compile(r"mServedInputConnection(?:Wrapper)?=(.*)")


def paste_how(pkg, ic):
    """Cách dán chữ ngoài ASCII vào app đang mở: "cav" = Ctrl+Alt+V (Termux) · "cv" = Ctrl+V (trình duyệt / WebView / Firefox — bỏ qua
       phím PASTE) · "key" = phím PASTE (app thường, như cũ). pkg = gói app đang mở ('' = không đọc được), ic = dòng kết nối nhập chữ
       của `dumpsys input_method` ('' = không đọc được)."""
    pkg, ic = pkg or "", ic or ""
    if pkg and PASTE_TERMUX and any(pkg == p or pkg.startswith(p + ".") for p in PASTE_CAV_PKGS): return "cav"
    if not PASTE_CV: return "key"
    if "org.chromium." in ic or "org.mozilla." in ic or "android.webkit.WebView" in ic: return "cv"
    if "connection=" in ic and "connection=null" not in ic: return "key"          # biết rõ ô đang nhận chữ là ô thường (EditText…) → phím PASTE
    low = pkg.lower()
    if pkg and (any(pkg == p.rstrip(".") or pkg.startswith(p if p.endswith(".") else p + ".") for p in PASTE_CV_PKGS) or "browser" in low): return "cv"
    return "key"
# 12/12c · #112 (video chủ shop thử trên iPhone 13:39): khách chạm vào Ô NHẬP CHỮ trong máy → web / app TỰ BẬT bàn phím, gõ thẳng vào ô
#   (trước đây phải bấm ⌨ → hộp "Gõ chữ vào máy" → chạm hộp → gõ → OK). App khách xin theo dõi bằng C_CMD {"cmd": "imewatch", "on": 1};
#   sau mỗi cú chạm / phím Enter·Tab·Back (DỒN: chạm liên tục chỉ đọc 1 lần, 0,3 giây sau cú CUỐI) máy chủ đọc `dumpsys input_method`
#   (~20 ms trong máy) → gửi S_IME {"ime": 1|0, "it": inputType Android, "n": số lượt chạm, "sq": dấu lần app XIN HIỆN bàn phím gần nhất}.
#   Bật = app chọn 1 ô chữ VÀ đang xin hiện bàn phím (mInputShown — giống hệt điện thoại thật: game giữ ô ẩn mà không xin bàn phím thì
#   không bật). "sq" đổi = khách vừa chạm lại đúng ô (Android 11+) → web bật lại dù khách đã tự cụp bàn phím. Chưa thấy ô chữ → đọc lại
#   1 lần sau 0,7 giây (trang web chọn ô chậm). Không xin thì không đọc gì (app cũ / máy tính không tốn thêm). STREAM_IME=0: tắt hẳn.
IME_WATCH = str(C.get("STREAM_IME", "1")).strip().lower() not in ("0", "off", "false", "no")
S_IME = 0x8C
IME_DELAY = 0.3
IME_CMD = ("dumpsys input_method | grep -E -B1 -A1 "
           "'mCurrentEditorInfo|mCurrentTextBoxAttribute|mServedInputConnection(Wrapper)?=|mInputShown=|reason=SHOW_[A-Z_]* inFullscreenMode'")
_IME_ED = re.compile(r"^\s*(?:mCurrentEditorInfo|mCurrentTextBoxAttribute):\s*(null)?\s*$")
_IME_IT = re.compile(r"\binputType=0x([0-9a-fA-F]+)")
_IME_T = re.compile(r"\btime=(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\.\d+)")


def ime_parse(out):
    """Chữ của `dumpsys input_method` (Android 9 → 15) → (on, inputType).
       on = kết nối nhập chữ (mServedInputConnection / …Wrapper) còn sống VÀ đang xin hiện bàn phím (mInputShown=true — đúng lúc
       điện thoại thật hiện bàn phím; game giữ ô ẩn đã cụp bàn phím → tắt), kể cả ô terminal TYPE_NULL (inputType = 0, #248).
       Android 9–12 ghi mCurrentTextBoxAttribute, 13+ ghi mCurrentEditorInfo (dòng ngay sau là "inputType=0x…").
       Không thấy phần của app (bản Android lạ) → theo mInputShown (bàn phím trong máy đang hiện)."""
    out = out or ""
    lines = out.splitlines()
    it, conn, ed, ed_null = 0, None, False, False
    for i, ln in enumerate(lines):
        m = _IME_ED.match(ln)
        if m and not ed:
            ed = True
            if m.group(1) is not None:
                ed_null = True
            elif i + 1 < len(lines):
                mm = _IME_IT.search(lines[i + 1])
                if mm: it = int(mm.group(1), 16)
            continue
        s = ln.strip()
        if conn is None and s.startswith(("mServedInputConnection=", "mServedInputConnectionWrapper=")):
            conn = s.split("=", 1)[1].strip()
    shown = "mInputShown=true" in out
    if not ed and conn is None: return shown, (1 if shown else 0)
    live = conn is None or (not conn.startswith("null") and "finished=true" not in conn)      # không thấy dòng kết nối (ROM lạ) → không xét
    if it == 0:
        return live and shown and (conn is not None or not ed_null), 0
    return live and (shown or "mInputShown=" not in out), it


def ime_sig(out):
    """Dấu lần app trong máy XIN HIỆN bàn phím gần nhất (Android 11+: mSoftInputShowHideHistory — dòng time= ngay trước
       "reason=SHOW_… inFullscreenMode"). Mỗi lần khách chạm vào ô chữ app lại xin hiện → dấu đổi. Android cũ / không có → "".
    """
    best, prev = "", ""
    for ln in (out or "").splitlines():
        if "reason=SHOW_" in ln:
            m = _IME_T.search(prev)
            if m and m.group(1) > best: best = m.group(1)
        prev = ln
    return re.sub(r"\D", "", best)


def ime_probe(serial):
    """→ (on, inputType, dấu xin hiện) · None khi adb lỗi / quá giờ (lượt đó bỏ, không báo sai cho khách)."""
    rc, out, _ = adb(serial, "shell", IME_CMD, timeout=4)
    if rc not in (0, 1) or (rc != 0 and out.strip()): return None     # grep không thấy dòng nào = 1 (máy không có ô nào) → coi là tắt
    on, it = ime_parse(out)
    return on, it, ime_sig(out)
_CAV_SAID = set()
_CV_SAID = set()
# 16/11 — HẾT QUAY MÃI "Máy chủ chưa bật được hình": lỗi lặt vặt lúc bật hình lần đầu → thử lại tại chỗ (app được giữ kết nối);
# adb KHÔNG thấy máy (máy đang tắt mà không phải "ngủ", Android treo / chưa lên) → gọi `phonectl wake` (CHỈ bật máy đang TẮT, không
# bao giờ khởi động lại máy đang chạy) + báo khách đúng tình trạng + trường fix="reboot" để app hiện nút "Khởi động lại máy".
FIRST_TRIES = 3                           # số lần thử bật hình lúc mở máy
FIRST_NEW_TRY_S = 18.0                    # quá chừng này giây thì không thử thêm lần mới (web chờ WELCOME tối đa 45 giây)
BOOT_IF_OFF = str(C.get("BOOT_IF_OFF", "1")).strip() != "0"
HUNG_S = max(20.0, _float_conf("BOOT_HUNG_S", 90.0))        # máy ĐANG CHẠY mà Android chưa trả lời quá chừng này giây → gợi ý khởi động lại
BOOT_AGAIN_S = 120.0                      # phonectl vừa báo máy lên xong mà adb vẫn không thấy → không gọi bật vòng lặp
MSG_NOVIDEO = "Máy chủ chưa lấy được hình của máy này. Bấm “Khởi động lại máy” để sửa (1–2 phút, dữ liệu giữ nguyên) — vẫn lỗi thì báo hỗ trợ."
MSG_NOWIN = "Máy chủ chưa lấy được hình của máy này — thử mở lại."   # 28/11a: trước "…từ cửa sổ máy…" (lộ cách lấy hình) → câu chung
# Cửa sổ giả lập của 1 máy quay lỗi (không ra khung / ngừng vẽ / chỉ ra hình đen) → trong WGC_BAD_MIN phút sau, mở máy đó lấy hình
# THẲNG từ Android luôn (khỏi chờ quay cửa sổ 6–15 giây mỗi lần mở). 0 = tắt (lần nào cũng thử quay cửa sổ trước như cũ).
WGC_BAD_S = max(0.0, _float_conf("WGC_BAD_MIN", 30.0)) * 60
# 14/11: khách mở máy mà màn hình Android đang TẮT (khách bấm nút nguồn, Android tự tắt, máy vừa tạo / vừa thức dậy) → scrcpy chạy với
# power_on=false và cửa sổ giả lập đều chỉ ra MÀN ĐEN. Mỗi lần mở máy: màn tắt → bật sáng (KEYCODE_WAKEUP, máy đang sáng thì không gửi
# phím) + bỏ màn khoá + giữ màn luôn sáng (Android quên khi khởi động lại / ảnh mẫu cũ). WAKE_ON_OPEN=0 → tắt.
WAKE_ON_OPEN = str(C.get("WAKE_ON_OPEN", "1")).strip() != "0"
_WGC_BAD = {}                                 # tên máy → lúc hết "quay cửa sổ lỗi"
def wgc_mark_bad(name):
    if WGC_BAD_S > 0 and name: _WGC_BAD[name] = time.time() + WGC_BAD_S
def wgc_is_bad(name):
    t = _WGC_BAD.get(name or "", 0)
    if t and t <= time.time(): _WGC_BAD.pop(name, None); return False
    return bool(t)
def _is_black(a):
    """Khung (numpy BGRA) gần như đen hết: lấy mẫu 1/8 mỗi chiều, không điểm nào sáng quá 24."""
    try: return a is not None and int(a[::8, ::8, :3].max()) < 25
    except Exception: return False
_RATE_MEM = {}                            # (uid, mã máy, loại đường) → {"k": kbps, "until": giữ tới lúc, "hs": số giây giữ, "lc": lúc nghẽn, "t": lúc ghi}
KEYCODE = {"back": 4, "home": 3, "recents": 187, "power": 26, "volup": 24, "voldown": 25, "menu": 82}

# loại tin nhắn (docs/STREAM-PROTOCOL.md)
C_HELLO, C_TOUCH, C_KEY, C_TEXT, C_SCROLL, C_CMD, C_PING, C_QUALITY, C_KEYFRAME, C_CLIP, C_BYE, C_ACK, C_AUDIO_CTL = 0x01, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A, 0x1D
S_WELCOME, S_VIDEO, S_SIZE, S_CLIP, S_PONG, S_ERROR, S_STATS, S_AUDIO_INFO, S_AUDIO = 0x81, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x89, 0x8A
C_RTC, S_RTC = 0x1E, 0x8B                  # 06/12a: báo hiệu đường UDP (WebRTC) — JSON {"t": offer/on/off/st …} · {"t": answer/err/down}
RTC_INPUT = (C_TOUCH, C_KEY, C_TEXT, C_SCROLL, C_CMD, C_CLIP)     # thao tác được phép đi kênh dữ liệu "in" (UDP)


# ================================================================ Supabase (khoá service — chỉ nằm trên máy chủ)
def sb(method, path, body=None, token=None, timeout=15, extra=None):
    h = {"apikey": KEY, "Authorization": "Bearer " + (token or KEY), "Content-Type": "application/json"}
    if extra: h.update(extra)
    req = urllib.request.Request(SB + path, data=json.dumps(body).encode() if body is not None else None, method=method, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        t = r.read().decode()
        return json.loads(t) if t.strip() else None


_ucache, _mcache = {}, {"t": 0, "v": {}}


SESS_GONE = "Tài khoản vừa đổi mật khẩu hoặc đã đăng xuất khỏi mọi thiết bị — hãy đăng nhập lại."
_SESS, _SESS_OFF = {}, [0.0]       # 13/12a · #131: session_id → (còn sống?, hết hạn đệm) · nghỉ hỏi tới lúc (máy chủ chưa chạy SQL v98)


def _jwt_sid(token):
    """13/12a · #131: mã phiên (session_id) trong token đăng nhập — token ĐÃ được /auth/v1/user kiểm ở whoami → đọc phần giữa là đủ."""
    try:
        p = token.split(".")[1]; p += "=" * (-len(p) % 4)
        s = json.loads(base64.urlsafe_b64decode(p.encode()).decode()).get("session_id")
        return s if isinstance(s, str) and re.fullmatch(r"[0-9a-fA-F-]{36}", s) else None
    except Exception:
        return None


def _sess_alive(sid):
    """13/12a · #131: phiên đăng nhập còn sống? True / False / None (không biết → KHÔNG ngắt oan). Hỏi SQL v98 cb_session_alive (khoá service),
       đệm 15 giây / phiên. Máy chủ Supabase chưa chạy v98 (404 / 4xx) → nghỉ hỏi 10 phút."""
    if not sid or SELFTEST: return None
    now = time.time()
    if now < _SESS_OFF[0]: return None
    c = _SESS.get(sid)
    if c and c[1] > now: return c[0]
    try: v = sb("POST", "/rest/v1/rpc/cb_session_alive", {"p_sid": sid}, timeout=8)
    except urllib.error.HTTPError as e:
        if 400 <= e.code < 500 and e.code != 429: _SESS_OFF[0] = now + 600
        return None
    except Exception:
        return None
    if v is not True and v is not False: return None
    if len(_SESS) > 5000: _SESS.clear()
    _SESS[sid] = (v, now + 15)
    return v


def whoami(token):
    if not token or len(token) > 4096: return None
    k = hashlib.sha256(token.encode()).hexdigest(); now = time.time(); c = _ucache.get(k)
    if c and c[1] > now: return c[0]
    try: u = sb("GET", "/auth/v1/user", token=token)
    except Exception: return None
    uid = u.get("id") if isinstance(u, dict) else None
    if not uid: return None
    try: p = (sb("GET", f"/rest/v1/profiles?id=eq.{uid}&select=role,locked") or [{}])[0]
    except Exception: p = {}
    if p.get("locked"): return None
    me = {"uid": uid, "admin": False}
    me["sid"] = _jwt_sid(token); me["role_admin"] = p.get("role") == "admin"            # 13/12a · #131
    if p.get("role") == "admin":            # 21.11l: admin = hàm SQL is_admin() của CHÍNH phiên này → đã bật xác minh 2 bước mà chưa nhập mã 6 số thì không phải admin
        try: me["admin"] = sb("POST", "/rest/v1/rpc/is_admin", {}, token=token) is True
        except Exception: me["admin"] = False                           # hỏi không được → không cho quyền admin (chặn chứ không mở)
    if len(_ucache) > 5000: _ucache.clear()
    _ucache[k] = (me, now + 120)
    return me


def maint():
    if time.time() - _mcache["t"] > 20:
        try: _mcache["v"] = sb("POST", "/rest/v1/rpc/cloudphone_status", {}) or {}
        except Exception: pass
        _mcache["t"] = time.time()
    return _mcache["v"]


def shared_with(pid, uid):
    try:
        rows = sb("GET", f"/rest/v1/cloud_phone_shares?phone_id=eq.{pid}&grantee_id=eq.{uid}&kind=eq.share&revoked=is.false&select=expires_at") or []
    except Exception:
        return False
    now = datetime.datetime.now(datetime.timezone.utc)
    for r in rows:
        e = r.get("expires_at")
        if not e: return True
        try:
            if datetime.datetime.fromisoformat(e.replace("Z", "+00:00")) > now: return True
        except Exception: pass
    return False


REAUTH_S = 20            # phiên đang mở: kiểm lại quyền mỗi 20 giây (chủ máy TẮT CHIA SẺ / chuyển máy / admin khoá máy → ngắt ngay)
def _share_now(pid, uid):
    """Còn được chia sẻ không: True / False / None (lỗi mạng — không kết luận, không ngắt oan)."""
    try: rows = sb("GET", f"/rest/v1/cloud_phone_shares?phone_id=eq.{pid}&grantee_id=eq.{uid}&kind=eq.share&revoked=is.false&select=expires_at")
    except Exception: return None
    now = datetime.datetime.now(datetime.timezone.utc)
    for r in rows or []:
        e = r.get("expires_at")
        if not e: return True
        try:
            if datetime.datetime.fromisoformat(e.replace("Z", "+00:00")) > now: return True
        except Exception: return True
    return False


def recheck(pid, me):
    """Phiên đang mở còn quyền không → None (còn) hoặc Deny (ngắt). Admin không bị kiểm."""
    if SELFTEST or not me or me.get("admin"): return None
    if not me.get("role_admin") and _sess_alive(me.get("sid")) is False: return Deny("AUTH", SESS_GONE)      # 13/12a · #131: phiên đã bị đăng xuất → ngắt
    try: rows = sb("GET", f"/rest/v1/cloud_phones?id=eq.{pid}&select=user_id,locked,locked_until,lock_reason")
    except Exception: return None
    if rows is None: return None
    if not rows: return Deny("NOT_YOURS", "Máy không còn tồn tại.")
    p = rows[0]
    if p.get("user_id") != me.get("uid") and _share_now(pid, me.get("uid")) is False:
        return Deny("REVOKED", "Chủ máy đã tắt chia sẻ hoặc đã chuyển máy — bạn không còn quyền dùng máy này.")
    if locked(p): return Deny("LOCKED", "Máy đang bị khoá: " + (p.get("lock_reason") or "liên hệ hỗ trợ."))
    return None


def locked(p):
    if not p.get("locked"): return False
    u = p.get("locked_until")
    if not u: return True
    try: return datetime.datetime.fromisoformat(u.replace("Z", "+00:00")) > datetime.datetime.now(datetime.timezone.utc)
    except Exception: return True


def phones_json():
    try: return {p["name"]: p for p in json.load(open(PHONES_JSON, encoding="utf-8")).get("phones", [])}
    except Exception: return {}


def phones_local():
    """30/11e · máy đang nằm TRÊN MÁY CHỦ NÀY: {tên máy: dòng phones.json}. Chưa có file (máy chủ chưa có máy nào) → {} · file đang được
       thay / hỏng → thử lại ngắn rồi None (= CHƯA BIẾT: coi như máy không ở đây — không bao giờ vào máy theo số cổng)."""
    for i in range(3):
        try:
            with open(PHONES_JSON, encoding="utf-8-sig") as f: d = json.load(f)
            return {p["name"]: p for p in (d.get("phones") or []) if isinstance(p, dict) and p.get("name")}
        except FileNotFoundError: return {}
        except Exception:
            if i < 2: time.sleep(0.15)
    return None


# 30/11e · 🪪 TRÙNG TÊN MÁY CHỦ. 30/11 một máy chủ bị ghi nhầm NODE_ID của máy chủ khác: khách của máy chủ kia mở máy, trúng địa chỉ của máy
# này, máy này thấy "đúng tên máy chủ" rồi vào THEO SỐ CỔNG ghi trên web — mà cổng đó ở đây là máy của KHÁCH KHÁC. Từ nay: chỉ vào máy có
# tên nằm trong danh sách máy của chính máy chủ này (phones.json), cổng lấy theo danh sách đó. cloudphoned thấy 2 máy cùng tên thì ghi
# logs/node-park.json ở máy đến sau → máy đó thôi ghi địa chỉ của mình đè lên dòng máy chủ trên web (publish_loop).
NODE_PARK_F = os.path.join(B, "logs", "node-park.json")
_foreign = {"t": {}, "kick": 0.0}


def node_parked():
    """cloudphoned vừa báo (≤ 15 phút) máy này KHÔNG phải chủ của tên NODE_ID → True."""
    try:
        with open(NODE_PARK_F, encoding="utf-8") as f: d = json.load(f)
        return bool(d.get("park")) and str(d.get("node") or "") == NODE_ID and time.time() - float(d.get("t") or 0) < 900
    except Exception:
        return False


def foreign_note(cont, unknown=False):
    """Ghi nhật ký (1 dòng / máy / 10 phút) + nhờ phonectl nhận lại máy lạc khỏi danh sách (tối đa 3 phút / lần, chạy tách rời)."""
    now = time.time()
    if now - _foreign["t"].get(cont, 0) >= 600:
        if len(_foreign["t"]) > 500: _foreign["t"].clear()
        _foreign["t"][cont] = now
        log(f"⛔ {cont}: web ghi máy này ở máy chủ {NODE_ID} nhưng " + ("CHƯA đọc được danh sách máy (phones.json)" if unknown else
            "máy KHÔNG nằm trên máy chủ này") + " → không cho vào (không vào theo số cổng: cổng đó ở đây là máy của khách khác). "
            "Nhiều máy bị thế này = 2 máy chủ đang trùng NODE_ID — xem thẻ máy chủ trên web admin.")
    if WIN and not unknown and now - _foreign["kick"] >= 180 and os.path.isfile(PHONECTL):
        _foreign["kick"] = now
        try: subprocess.Popen([sys.executable, PHONECTL, "nhanlai"], cwd=B, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                              stdin=subprocess.DEVNULL, creationflags=0x08000000)
        except Exception: pass



def _ascii_vi(s):
    """05/12: bỏ dấu tiếng Việt (adb `input text` chỉ gõ được chữ ASCII): "Xin chào Đà Nẵng" → "Xin chao Da Nang"; ký tự khác ngoài ASCII bỏ."""
    import unicodedata
    s = unicodedata.normalize("NFD", s.replace("đ", "d").replace("Đ", "D"))
    return "".join(ch for ch in s if unicodedata.category(ch) != "Mn" and (32 <= ord(ch) < 127 or ch in "\n\t"))


def input_text_cmd(s):
    """05/12: lệnh shell gõ chữ ở chế độ dự phòng (khi scrcpy hỏng). Trước: xuống dòng KHÔNG được thoát → dòng sau chạy thành
       lệnh shell trên máy; chữ có dấu ra rác. Nay: mỗi đoạn bọc nháy đơn (shell không hiểu gì bên trong), xuống dòng = phím Enter (66),
       tab = phím Tab (61), chữ có dấu → bỏ dấu, dấu cách → %s (cách của `input text`). Trả "" nếu không còn gì để gõ."""
    out = []
    for i, line in enumerate(_ascii_vi(str(s or "")).replace("\r\n", "\n").replace("\r", "\n").split("\n")):
        if i: out.append("input keyevent 66")
        for j, seg in enumerate(line.split("\t")):
            if j: out.append("input keyevent 61")
            if seg: out.append("input text '" + seg.replace("'", "'\\''").replace(" ", "%s") + "'")
    return "; ".join(out[:400])


class Deny(Exception):
    def __init__(self, code, msg, **extra): super().__init__(msg); self.code, self.msg, self.extra = code, msg, extra


class NoWindow(Deny):
    """Không thấy cửa sổ giả lập của máy (máy đang TẮT — hoặc cửa sổ bị ẩn / đổi tên trong khi Android vẫn chạy)."""


class WinBad(Deny):
    """Cửa sổ máy có nhưng kích thước lỗi (đang khởi động / thu nhỏ) → thử lấy hình thẳng từ Android."""


class CapGone(Deny):
    """17/11a: Windows ĐÓNG phiên quay cửa sổ ngay khi vừa bắt đầu (cửa sổ ẩn, màn hình máy chủ không vẽ, máy đang tắt…).
       Android còn chạy → phiên lấy hình thẳng từ Android; máy tắt thật → báo khách như cũ."""


class AdbGone(RuntimeError):
    """adb không thấy máy (máy tắt, Android treo / chưa lên, adb đứt) — thử bật hình lại ngay là vô ích."""


def err_json(code, msg, **extra):
    """Gói S_ERROR. Trường phụ (app mới đọc, app cũ bỏ qua): fix="reboot" → hiện nút Khởi động lại máy · boot=1 → máy đang được bật."""
    d = {"code": code, "msg": msg}; d.update({k: v for k, v in extra.items() if v})
    return json.dumps(d, ensure_ascii=False).encode()


_REALCOL = {"off": 0.0}                     # 28/11e: web chưa có cột real_device (chưa chạy SQL v70) → tới lúc này mới hỏi lại


class CaptureBlocked(Exception):
    """Windows không cho quay cửa sổ giả lập (hoặc quay mà không ra khung nào) → phiên này lấy hình THẲNG từ Android (scrcpy)."""


def authorize(hello):
    """Kiểm tra quyền xem máy. Trả về (me, phone row)."""
    pid = str(hello.get("phone") or "")
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", pid): raise Deny("BAD", "Thiếu mã máy.")
    if SELFTEST: return {"uid": "test", "admin": True}, {"id": pid, "name": "Máy thử", "container": "selftest", "port": 0, "android": "9", "status": "active"}
    me = whoami(hello.get("token") or "")
    if not me: raise Deny("AUTH", "Phiên đăng nhập hết hạn, hãy đăng nhập lại.")
    if not me.get("admin") and not me.get("role_admin") and _sess_alive(me.get("sid")) is False: raise Deny("AUTH", SESS_GONE)   # 13/12a · #131
    cols = "id,user_id,name,container,port,node,status,locked,locked_until,lock_reason,android,fps"
    rows = None
    if time.time() > _REALCOL["off"]:                       # 28/11e (SQL v70): đơn máy THẬT có cột real_device
        try: rows = sb("GET", f"/rest/v1/cloud_phones?id=eq.{pid}&select={cols},real_device") or []
        except urllib.error.HTTPError as e:
            if e.code != 400: raise
            _REALCOL["off"] = time.time() + 600                # web chưa chạy SQL v70 → đọc như cũ 10 phút
    if rows is None: rows = sb("GET", f"/rest/v1/cloud_phones?id=eq.{pid}&select={cols}") or []
    if not rows: raise Deny("NOT_YOURS", "Không tìm thấy máy.")
    p = rows[0]
    if not (me["admin"] or p.get("user_id") == me["uid"] or shared_with(pid, me["uid"])): raise Deny("NOT_YOURS", "Đây không phải máy của bạn.")
    n = p.get("node")
    if not (n == NODE_ID or (not n and PRIMARY)): raise Deny("OFFLINE", "Máy nằm ở máy chủ khác — hãy mở lại.")
    if p.get("status") != "active": raise Deny("OFFLINE", "Máy chưa chạy (đang tạo, tạm dừng hoặc đã hết hạn).")
    if locked(p) and not me["admin"]: raise Deny("LOCKED", "Máy đang bị khoá: " + (p.get("lock_reason") or "liên hệ hỗ trợ."))
    if (maint().get("maint")) and not me["admin"]: raise Deny("MAINT", maint().get("maint_msg") or "Hệ thống đang bảo trì, quay lại sau ít phút.")
    if p.get("real_device"):                              # 28/11e · 📱 BlueReal: điện thoại THẬT cắm USB vào máy chủ này → adb theo số máy (serial)
        try: d = (sb("GET", f"/rest/v1/real_devices?id=eq.{p['real_device']}&select=serial,node,status") or [None])[0]
        except Exception: d = None
        if not d or not d.get("serial") or d.get("node") != NODE_ID:
            raise Deny("OFFLINE", "Máy thật chưa sẵn sàng ở máy chủ này — thử lại sau ít phút.")
        p["serial"], p["real"] = d["serial"], True
        p["container"] = p.get("container") or "real_" + str(p["real_device"])[:8]
        p["port"] = p.get("port") or 0
        return me, p
    cont = str(p.get("container") or "")
    loc = phones_local(); ps = (loc or {}).get(cont)
    if ps and ps.get("port") and str(ps["port"]) != str(p.get("port") or ""):
        p["port"] = ps["port"]          # cổng adb THẬT trên máy này (phonectl sửa khi giả lập đổi số máy) — web có thể chưa kịp cập nhật
    if not cont or not p.get("port"): raise Deny("OFFLINE", "Máy chưa sẵn sàng, thử lại sau ít giây.")
    if not ps:                          # 30/11e: máy KHÔNG nằm trên máy chủ này → không bao giờ vào theo số cổng (xem ghi chú 🪪 ở trên)
        foreign_note(cont, loc is None)
        raise Deny("OFFLINE", "Máy chưa sẵn sàng, thử lại sau ít giây." if loc is None else "Máy nằm ở máy chủ khác — hãy mở lại.")
    return me, p


# ================================================================ Quay cửa sổ (Windows Graphics Capture)
if WIN:
    import ctypes.wintypes as wt
    U32 = ctypes.windll.user32
    try: ctypes.windll.shcore.SetProcessDpiAwareness(2)      # toạ độ điểm ảnh thật (không bị phóng to Windows làm lệch)
    except Exception:
        try: U32.SetProcessDPIAware()
        except Exception: pass
    EnumProc = ctypes.WINFUNCTYPE(ctypes.c_bool, wt.HWND, wt.LPARAM)

    def win_title(h):
        n = U32.GetWindowTextLengthW(h)
        if not n: return ""
        b = ctypes.create_unicode_buffer(n + 1); U32.GetWindowTextW(h, b, n + 1); return b.value

    GWL_STYLE, GWL_EXSTYLE, WS_EX_TOOLWINDOW, WS_EX_APPWINDOW, GW_OWNER = -16, -20, 0x80, 0x40000, 4
    _K32 = ctypes.WinDLL("kernel32")
    _K32.OpenProcess.restype = ctypes.c_void_p; _K32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    _K32.QueryFullProcessImageNameW.argtypes = [ctypes.c_void_p, wt.DWORD, wt.LPWSTR, ctypes.POINTER(wt.DWORD)]
    _K32.CloseHandle.argtypes = [ctypes.c_void_p]
    # Cửa sổ có chữ trùng tên máy nhưng KHÔNG phải giả lập (PowerShell đang chạy lệnh, Notepad mở file nhật ký…) → bỏ qua
    NOT_EMU = {"python.exe", "pythonw.exe", "powershell.exe", "pwsh.exe", "cmd.exe", "conhost.exe", "windowsterminal.exe", "openconsole.exe",
               "notepad.exe", "notepad++.exe", "explorer.exe", "chrome.exe", "msedge.exe", "firefox.exe", "code.exe", "taskmgr.exe",
               "mmc.exe", "blueserver.exe", "bluerobloxpc.exe"}

    def proc_of(h):
        """(tên tiến trình viết thường, pid) của cửa sổ."""
        pid = wt.DWORD(); U32.GetWindowThreadProcessId(h, ctypes.byref(pid)); name = ""
        hp = _K32.OpenProcess(0x1000, False, pid.value)                     # PROCESS_QUERY_LIMITED_INFORMATION
        if hp:
            try:
                buf = ctypes.create_unicode_buffer(520); n = wt.DWORD(520)
                if _K32.QueryFullProcessImageNameW(hp, 0, buf, ctypes.byref(n)): name = re.split(r"[\\/]", buf.value)[-1].lower()
            finally: _K32.CloseHandle(hp)
        return name, pid.value

    def _same_name(name):
        exact, prefix = [], []
        def cb(h, _):
            t = win_title(h)
            if t == name: exact.append(h)
            elif t and (t.startswith(name) or (name in t and len(name) >= 8)): prefix.append(h)
            return True
        U32.EnumWindows(EnumProc(cb), 0)
        return [h for h in exact if proc_of(h)[0] not in NOT_EMU], [h for h in prefix if proc_of(h)[0] not in NOT_EMU]

    def _rank(h):                 # cửa sổ THẬT của máy: đang hiện, có phần vẽ Android, to nhất (giả lập có thể có cửa sổ ẩn phụ trùng tên)
        l, t, r, b = rect_of(h)
        return (bool(U32.IsWindowVisible(h)), render_child(h) is not None, max(0, r - l) * max(0, b - t))

    def find_window(name):
        for hs in _same_name(name):
            if hs:
                h = max(hs, key=_rank); return h, win_title(h)
        return None, None

    def win_info(h):
        """1 dòng mô tả cửa sổ (ghi nhật ký khi Windows không cho quay)."""
        try:
            cls = ctypes.create_unicode_buffer(256); U32.GetClassNameW(h, cls, 256)
            ex = U32.GetWindowLongW(h, GWL_EXSTYLE) & 0xFFFFFFFF; st = U32.GetWindowLongW(h, GWL_STYLE) & 0xFFFFFFFF
            cloak = ctypes.c_int(0); ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 14, ctypes.byref(cloak), 4)    # DWMWA_CLOAKED
            l, t, r, b = rect_of(h); pn, pid = proc_of(h)
            fl = [k for k, on in (("đang hiện", U32.IsWindowVisible(h)), ("thu nhỏ", U32.IsIconic(h)), ("chạy ngầm/tool", ex & WS_EX_TOOLWINDOW),
                                   ("app", ex & WS_EX_APPWINDOW), ("cửa sổ con", st & 0x40000000), ("có cửa sổ chủ", U32.GetWindow(h, GW_OWNER)),
                                   ("bị che (cloaked)", cloak.value)) if on]
            return f"hwnd={int(h):#x} '{win_title(h)}' lớp={cls.value} {pn or '?'}:{pid} {r - l}x{b - t} tại ({l},{t}) [{', '.join(fl) or '-'}]"
        except Exception as e:
            return f"hwnd={h} ({e!r})"

    def rect_of(h):
        r = wt.RECT(); U32.GetWindowRect(h, ctypes.byref(r)); return r.left, r.top, r.right, r.bottom

    # Chỗ đỗ cửa sổ máy khách chạy ngầm — GIỐNG HỆT park_xy trong phonectl.py (phonectl đỗ, bluestream quay).
    # KHÔNG dùng (-32000, -32000) = toạ độ cửa sổ thu nhỏ: Windows Graphics Capture báo "The parameter is incorrect".
    PARK = (C.get("PARK") or "corner").strip().lower()       # corner: góc phải dưới màn hình chính, lộ PARK_SHOW điểm ảnh · screen: nằm hẳn trong màn hình
    PARK_SHOW = max(4, int(C.get("PARK_SHOW") or 24))
    KEEP_PROP = "CloudBlueKeep"                              # cửa sổ phải nằm hẳn trong màn hình mới quay được → phonectl không dời đi

    def park_xy(rc, mode=None):
        sw, sh = U32.GetSystemMetrics(0), U32.GetSystemMetrics(1)
        if (mode or PARK) == "screen": return max(0, sw - (rc[2] - rc[0])), max(0, sh - (rc[3] - rc[1]))
        return sw - PARK_SHOW, sh - PARK_SHOW

    def park(h, mode=None):
        x, y = park_xy(rect_of(h), mode)
        U32.SetWindowPos(h, 1, x, y, 0, 0, 0x0001 | 0x0010)                  # HWND_BOTTOM, giữ kích thước, không lấy focus
        return x, y

    def on_screen(h):
        l, t, r, b = rect_of(h)
        return l >= 0 and t >= 0 and r <= U32.GetSystemMetrics(0) and b <= U32.GetSystemMetrics(1)

    def frame_bounds(h):          # vùng Windows Graphics Capture quay thật (không gồm bóng đổ)
        r = wt.RECT()
        if ctypes.windll.dwmapi.DwmGetWindowAttribute(h, 9, ctypes.byref(r), ctypes.sizeof(r)) == 0: return r.left, r.top, r.right, r.bottom
        return rect_of(h)

    def render_child(h):          # cửa sổ con LỚN NHẤT = phần màn hình Android (LDPlayer / MuMu / MEmu đều vậy)
        kids = []
        def cb(c, _):
            if U32.IsWindowVisible(c):
                l, t, r_, b_ = rect_of(c)
                if r_ - l > 50 and b_ - t > 50: kids.append(((r_ - l) * (b_ - t), (l, t, r_, b_)))
            return True
        U32.EnumChildWindows(h, EnumProc(cb), 0)
        return max(kids)[1] if kids else None


class WindowSource:
    """Giữ KHUNG MỚI NHẤT của phần màn hình Android trong cửa sổ giả lập."""
    def __init__(self, name):
        self.name, self.latest, self.n, self.size_change = name, None, 0, None
        self.cond = threading.Condition(); self.stopping = False; self.ctl = None; self.closed = False; self.gen = 0

    def open(self):
        """Tìm cửa sổ máy → quay. Không quay được ở chỗ đỗ hiện tại → thử lại với cửa sổ nằm HẲN trong màn hình (đánh dấu để
           phonectl không dời đi). Vẫn không được → CaptureBlocked (phiên chuyển sang lấy hình thẳng từ Android)."""
        import numpy as np  # noqa: F401  (windows_capture trả numpy)
        from windows_capture import WindowsCapture
        h, title = find_window(self.name)
        if not h: raise NoWindow("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
        if U32.IsIconic(h): U32.ShowWindow(h, 4); time.sleep(0.6)       # thu nhỏ thì Windows không vẽ → hiện lại (không cướp chuột)
        elif not U32.IsWindowVisible(h): U32.ShowWindow(h, 4); time.sleep(0.4)   # bị ẩn hẳn → Windows không cho quay → hiện lại
        l, t, r, b = rect_of(h)
        if l <= -30000 and t <= -30000:              # chỗ đỗ CŨ = toạ độ cửa sổ thu nhỏ → Windows không quay được → dời về chỗ đỗ mới
            x, y = park(h); time.sleep(0.3)
            log(f"  {self.name}: dời cửa sổ từ ({l},{t}) về chỗ đỗ mới ({x},{y}) — ở (-32000,-32000) Windows không quay được")
        try:
            return self._open_at(h, title, WindowsCapture)
        except CaptureBlocked:
            if self.stopping or on_screen(h): raise
        x, y = park(h, "screen"); U32.SetPropW(h, KEEP_PROP, 1); time.sleep(0.4)
        log(f"  {self.name}: thử lại với cửa sổ nằm hẳn trong màn hình ({x},{y})")
        try:
            wh = self._open_at(h, title, WindowsCapture)
        except CaptureBlocked:
            U32.RemovePropW(h, KEEP_PROP); park(h)   # trong màn hình cũng không quay được → trả về chỗ đỗ cho gọn
            raise
        log(f"  {self.name}: ✓ cửa sổ nằm hẳn trong màn hình thì quay được → giữ ở đó (muốn mọi máy đỗ như vậy: PARK=screen trong cloudphone.conf)")
        return wh

    def _halt(self):
        """Dừng phiên quay đang chạy (khung đến muộn của phiên cũ bị bỏ qua nhờ số thế hệ gen)."""
        self.gen += 1
        ctl, self.ctl = self.ctl, None
        try:
            if ctl is not None and hasattr(ctl, "stop"): ctl.stop()
        except Exception: pass

    def _open_at(self, h, title, WindowsCapture):
        self.latest = None; self.closed = False; self.size_change = None
        fb = frame_bounds(h); ch = render_child(h) or fb
        self.cx, self.cy = max(0, ch[0] - fb[0]), max(0, ch[1] - fb[1])
        self.cw, self.ch = (ch[2] - ch[0]) & ~1, (ch[3] - ch[1]) & ~1
        self.fw, self.fh = fb[2] - fb[0], fb[3] - fb[1]
        if self.cw < 64 or self.ch < 64: raise WinBad("OFFLINE", "Cửa sổ máy đang lỗi kích thước — thử lại sau ít giây.")
        src = self; my = self.gen

        def make():
            # Quay theo SỐ CỬA SỔ (hwnd): tìm theo tên thì windows-capture bỏ qua cửa sổ "chạy ngầm" (tool window)
            try: cap = WindowsCapture(cursor_capture=None, draw_border=None, window_hwnd=int(h))
            except TypeError: cap = WindowsCapture(cursor_capture=None, draw_border=None, window_name=title)   # windows-capture bản cũ

            @cap.event
            def on_frame_arrived(frame, ictl):
                if src.stopping or src.gen != my:
                    try: ictl.stop()
                    except Exception: pass
                    return
                a = frame.frame_buffer                       # (cao, rộng, 4) BGRA
                if abs(a.shape[1] - src.fw) > 6 or abs(a.shape[0] - src.fh) > 6:
                    src.size_change = (a.shape[1], a.shape[0], time.time()); return
                src.size_change = None
                sub = a[src.cy:src.cy + src.ch, src.cx:src.cx + src.cw]
                if sub.shape[0] != src.ch or sub.shape[1] != src.cw: return
                buf = sub.copy()                             # thư viện dùng lại bộ nhớ khung → phải chép
                with src.cond:
                    src.latest = buf; src.n += 1; src.cond.notify_all()

            @cap.event
            def on_closed():
                if src.gen != my: return
                src.closed = True
                with src.cond: src.cond.notify_all()
            return cap

        # Windows CHỈ cho quay cửa sổ có trong Alt+Tab (CreateForWindow báo lỗi → "Failed to convert item to GraphicsCaptureItem").
        # Cửa sổ máy khách "chạy ngầm" (phonectl hide: kiểu tool window) → tạm thành cửa sổ thường lúc bắt đầu quay,
        # có hình rồi trả lại kiểu cũ (đổi kiểu SAU khi đã bắt đầu quay không làm dừng quay).
        ex0 = U32.GetWindowLongW(h, GWL_EXSTYLE)
        ex_cap = (ex0 | WS_EX_APPWINDOW) & ~WS_EX_TOOLWINDOW
        changed = False; errs = []
        try:
            if ex0 != ex_cap and ((ex0 & WS_EX_TOOLWINDOW) or U32.GetWindow(h, GW_OWNER)):
                U32.SetWindowLongW(h, GWL_EXSTYLE, ex_cap); changed = True
            for k in range(2):
                try:
                    self.ctl = make().start_free_threaded(); errs = []; break
                except Exception as e:
                    errs.append(str(e).replace("Capture session threw an exception: ", "")[:110])
                    if k or "GraphicsCaptureItem" not in str(e): break
                    # lần 2: ẩn → đổi kiểu → hiện lại không lấy focus (như phonectl hide) để Windows tính lại cửa sổ có trong Alt+Tab
                    U32.ShowWindow(h, 0); U32.SetWindowLongW(h, GWL_EXSTYLE, ex_cap); U32.ShowWindow(h, 4); changed = True; time.sleep(0.5)
            if not errs:
                t0 = time.time()
                with self.cond:
                    while self.latest is None and time.time() - t0 < 6 and not self.closed and not self.stopping:
                        self.cond.wait(0.2)
        finally:
            if changed: U32.SetWindowLongW(h, GWL_EXSTYLE, ex0)
        if errs:
            log(f"  {self.name}: Windows không cho quay cửa sổ ({' | '.join(errs)})")
            for x in [y for hs in _same_name(self.name) for y in hs][:4]: log(f"    · {win_info(x)}")
            raise CaptureBlocked("Windows không cho quay cửa sổ giả lập")
        if self.latest is None:
            gone, stopping = self.closed, self.stopping
            self._halt()
            if stopping: raise Deny("OFFLINE", MSG_NOWIN)
            if gone: raise CapGone("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
            log(f"  {self.name}: cửa sổ không ra khung hình nào sau 6 giây — {win_info(h)}")
            raise CaptureBlocked("cửa sổ giả lập không ra hình")
        # Phải RA HÌNH LIÊN TỤC: giả lập ở cửa sổ khuất / chạy ngầm có thể ngừng vẽ (MuMu: chỉ 1 khung đầu rồi 0 khung/giây)
        # → app thấy hình ĐỨNG. Giả lập đang vẽ thì vẽ đều mỗi khung dù màn hình Android đứng yên.
        n1, t1 = self.n, time.time()
        with self.cond:
            while self.n < n1 + 4 and time.time() - t1 < 2.5 and not self.closed and not self.stopping:
                self.cond.wait(0.2)
        if self.n < n1 + 4:
            k, gone, stopping = self.n - n1, self.closed, self.stopping
            self._halt()
            if stopping: raise Deny("OFFLINE", MSG_NOWIN)
            if gone: raise CapGone("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
            log(f"  {self.name}: cửa sổ chỉ ra {k} khung mới trong 2,5 giây (giả lập ngừng vẽ khi cửa sổ khuất?) — {win_info(h)}")
            raise CaptureBlocked("giả lập không vẽ hình liên tục ở cửa sổ này")
        # Ra hình đều mà TOÀN ĐEN (giả lập mất hình sau khi card đồ hoạ treo / cửa sổ khuất…) → khách thấy màn đen. Chờ thêm 2 giây
        # (màn đen thật lúc chuyển cảnh thì sẽ hết); vẫn đen → lấy hình thẳng từ Android (đen thật thì scrcpy cũng ra đúng màn đó).
        if _is_black(self.latest):
            t2 = time.time()
            with self.cond:
                while _is_black(self.latest) and time.time() - t2 < 2.0 and not self.closed and not self.stopping:
                    self.cond.wait(0.25)
            if _is_black(self.latest) and not self.closed and not self.stopping:
                self._halt()
                log(f"  {self.name}: cửa sổ giả lập chỉ ra hình ĐEN — {win_info(h)}")
                raise CaptureBlocked("cửa sổ giả lập chỉ ra hình đen")
        return self.cw, self.ch

    def resized(self):
        s = self.size_change
        return bool(s and time.time() - s[2] < 2 and abs(s[0] - self.fw) + abs(s[1] - self.fh) > 6)

    def stop(self):
        self.stopping = True
        with self.cond: self.cond.notify_all()
        self._halt()


# ================================================================ Quay bằng PrintWindow (Windows 10 bản cũ, VD 1511)
# Windows Graphics Capture (thư viện windows-capture) chỉ có từ Windows 10 bản 1903. Bản cũ hơn → import báo
# "DLL load failed … specified procedure could not be found" → quay bằng PrintWindow(PW_RENDERFULLCONTENT) thay thế:
# chạy từ Windows 8.1, lấy được cả phần vẽ DirectX/OpenGL, cửa sổ đã đẩy ra ngoài màn hình vẫn quay được (chỉ không được thu nhỏ).
_WGC = {"ok": None, "why": ""}
def wgc_ok():
    """Dùng được Windows Graphics Capture? (thử import 1 lần rồi nhớ). Ép quay PrintWindow: CAPTURE=gdi trong cloudphone.conf."""
    if _WGC["ok"] is None:
        if (C.get("CAPTURE") or "").strip().lower() == "gdi": _WGC.update(ok=False, why="CAPTURE=gdi")
        else:
            try:
                import windows_capture  # noqa: F401
                _WGC["ok"] = True
            except Exception as e:
                _WGC.update(ok=False, why=repr(e)[:160])
        if not _WGC["ok"]: log(f"⚠ Windows này không dùng được Windows Graphics Capture ({_WGC['why']})")
    return _WGC["ok"]

if WIN:
    _G32 = ctypes.WinDLL("gdi32"); _U32 = ctypes.WinDLL("user32"); _HP = ctypes.c_void_p
    for _n, _r, _a in (("CreateCompatibleDC", _HP, [_HP]), ("DeleteDC", wt.BOOL, [_HP]), ("SelectObject", _HP, [_HP, _HP]), ("DeleteObject", wt.BOOL, [_HP])):
        _f = getattr(_G32, _n); _f.restype = _r; _f.argtypes = _a
    _G32.CreateDIBSection.restype = _HP
    _G32.CreateDIBSection.argtypes = [_HP, ctypes.c_void_p, wt.UINT, ctypes.POINTER(ctypes.c_void_p), _HP, wt.DWORD]
    for _n, _r, _a in (("GetDC", _HP, [_HP]), ("ReleaseDC", ctypes.c_int, [_HP, _HP]), ("PrintWindow", wt.BOOL, [_HP, _HP, wt.UINT]),
                       ("IsWindow", wt.BOOL, [_HP]), ("IsIconic", wt.BOOL, [_HP])):
        _f = getattr(_U32, _n); _f.restype = _r; _f.argtypes = _a

    class _BIH(ctypes.Structure):
        _fields_ = [("biSize", wt.DWORD), ("biWidth", ctypes.c_long), ("biHeight", ctypes.c_long), ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                    ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD), ("biXPelsPerMeter", ctypes.c_long), ("biYPelsPerMeter", ctypes.c_long),
                    ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class GdiSource:
    """Giữ KHUNG MỚI NHẤT của phần màn hình Android trong cửa sổ giả lập — quay bằng PrintWindow (Windows 10 bản cũ)."""
    def __init__(self, name, fps=60):
        self.name, self.latest, self.n, self.size_change = name, None, 0, None
        self.cond = threading.Condition(); self.stopping = False; self.closed = False
        self.fps = max(10, min(int(fps or 60), 60)); self.h = None

    def open(self):
        import numpy as np
        self.np = np
        h, title = find_window(self.name)
        if not h: raise NoWindow("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
        if _U32.IsIconic(h): U32.ShowWindow(h, 4); time.sleep(0.6)       # thu nhỏ thì Windows không vẽ → hiện lại
        self.h = h
        wl, wtp, wr, wb = rect_of(h)                                       # PrintWindow vẽ cả cửa sổ, gốc = góc cửa sổ
        rc = render_child(h) or (wl, wtp, wr, wb)
        self.fw, self.fh = wr - wl, wb - wtp
        self.cx, self.cy = max(0, rc[0] - wl), max(0, rc[1] - wtp)
        self.cw = (min(rc[2], wr) - max(rc[0], wl)) & ~1
        self.ch = (min(rc[3], wb) - max(rc[1], wtp)) & ~1
        if self.cw < 64 or self.ch < 64: raise WinBad("OFFLINE", "Cửa sổ máy đang lỗi kích thước — thử lại sau ít giây.")
        threading.Thread(target=self._run, daemon=True).start()
        t0 = time.time()
        with self.cond:
            while self.latest is None and time.time() - t0 < 6 and not self.closed and not self.stopping:
                self.cond.wait(0.2)
        if self.latest is None:
            self.stop(); raise Deny("OFFLINE", MSG_NOWIN)
        return self.cw, self.ch

    def _alloc(self, w, h):
        bi = _BIH(); bi.biSize = ctypes.sizeof(_BIH); bi.biWidth = w; bi.biHeight = -h; bi.biPlanes = 1; bi.biBitCount = 32
        sdc = _U32.GetDC(None)
        mdc = _G32.CreateCompatibleDC(sdc)
        _U32.ReleaseDC(None, sdc)
        bits = ctypes.c_void_p()
        bmp = _G32.CreateDIBSection(mdc, ctypes.byref(bi), 0, ctypes.byref(bits), None, 0) if mdc else None
        if not mdc or not bmp or not bits.value:
            if bmp: _G32.DeleteObject(bmp)
            if mdc: _G32.DeleteDC(mdc)
            raise OSError("không tạo được vùng nhớ hình (CreateDIBSection)")
        old = _G32.SelectObject(mdc, bmp)
        arr = self.np.ctypeslib.as_array(ctypes.cast(bits, ctypes.POINTER(ctypes.c_ubyte)), shape=(h, w, 4))   # BGRA, hàng trên cùng trước
        return mdc, bmp, old, arr

    def _free(self, g):
        if not g: return
        mdc, bmp, old, _ = g
        try: _G32.SelectObject(mdc, old)
        except Exception: pass
        try: _G32.DeleteObject(bmp); _G32.DeleteDC(mdc)
        except Exception: pass

    def _run(self):
        g = None; size = None; step = 1.0 / self.fps; dark_since = None; warned = False
        try:
            while not self.stopping:
                t0 = time.perf_counter()
                if not _U32.IsWindow(self.h): self.closed = True; break             # cửa sổ máy đã đóng (máy tắt / khởi động lại)
                l, t, r, b = rect_of(self.h); w, hh = r - l, b - t
                if w < 64 or hh < 64 or _U32.IsIconic(self.h): time.sleep(0.2); continue
                if abs(w - self.fw) > 6 or abs(hh - self.fh) > 6:                     # đổi cỡ (xoay máy…) → phiên bật lại bộ quay
                    self.size_change = (w, hh, time.time()); time.sleep(0.1); continue
                self.size_change = None
                if size != (w, hh):
                    self._free(g); g = None
                    g = self._alloc(w, hh); size = (w, hh)
                if _U32.PrintWindow(self.h, g[0], 2):                                 # 2 = PW_RENDERFULLCONTENT
                    sub = g[3][self.cy:self.cy + self.ch, self.cx:self.cx + self.cw]
                    if sub.shape[0] == self.ch and sub.shape[1] == self.cw:
                        buf = sub.copy()
                        if self.n % 30 == 0:                                          # hình đen mãi → ghi nhật ký 1 lần (để đổi chế độ vẽ)
                            if int(buf[::24, ::24, :3].max()) < 8:
                                dark_since = dark_since or time.time()
                                if not warned and time.time() - dark_since > 8:
                                    warned = True
                                    log(f"  ⚠ {self.name}: PrintWindow chỉ lấy được hình ĐEN — đổi chế độ vẽ của máy MEmu (DirectX ↔ OpenGL) rồi thử lại")
                            else: dark_since = None
                        with self.cond:
                            self.latest = buf; self.n += 1; self.cond.notify_all()
                d = step - (time.perf_counter() - t0)
                if d > 0: time.sleep(d)
        except Exception as e:
            if not self.stopping: log("  lỗi quay hình (PrintWindow):", repr(e)); self.closed = True
        finally:
            self._free(g)
            with self.cond: self.cond.notify_all()

    def resized(self):
        s = self.size_change
        return bool(s and time.time() - s[2] < 2 and abs(s[0] - self.fw) + abs(s[1] - self.fh) > 6)

    def stop(self):
        self.stopping = True
        with self.cond: self.cond.notify_all()



# ================================================================ 28/12a · #114: lấy hình THẲNG từ bộ vẽ của MuMu (Windows cũ không có WGC)
# Đo thật 28/12 (máy « Máy 6GB » win38, Windows 10 1511): không có WGC → máy MuMu chỉ lấy hình bằng scrcpy = bộ nén PHẦN MỀM trong máy ảo
# (c2.android.avc.encoder) → lướt chỉ ra 12–20 khung/giây, chạm → hình ~160 ms; máy thật (nén phần cứng) cùng thao tác ra 60 khung/giây.
# MuMu có sẵn thư viện external_renderer_ipc.dll (nemu_capture_display): đọc khung đã vẽ của máy ảo ~3–6 ms / khung, ra đủ 55–60 khung/giây
# kể cả khi cửa sổ thu nhỏ / ẩn / đỗ ngoài màn hình → nén bằng card NVIDIA như đường quay cửa sổ (WGC). Lỗi ở máy nào → máy đó lấy hình bằng
# scrcpy như cũ WGC_BAD_MIN phút. Chỉ máy chủ MuMu KHÔNG có WGC (Windows có WGC giữ quay cửa sổ). Tắt: STREAM_NEMU=0 · ép dùng: CAPTURE=nemu.
NEMU_ON = str(C.get("STREAM_NEMU", "1")).strip().lower() not in ("0", "off", "false", "no")
NEMU_DLL = "external_renderer_ipc.dll"
NEMU_BENCH_FPS = max(5.0, _float_conf("STREAM_NEMU_BENCH_FPS", 60.0))  # 28/12b: card nén 720×1280 chậm hơn chừng này khung/giây (card kẹt xung) → không dùng
NEMU_OVER = max(1.0, min(_float_conf("STREAM_NEMU_OVER", 2.0), 4.0))   # 28/12d: lấy khung nhanh gấp chừng này số khung bộ nén cần (≤ 60/giây) → khung đưa đi mới hơn ≤ 1 nhịp
NEMU_KEEP_S = max(0.0, min(_float_conf("STREAM_NEMU_KEEP_S", 0.1), 1.0))   # 28/12e: màn đứng yên → chỉ gửi lại khung cũ mỗi chừng này giây (như scrcpy 100 ms); 0 = gửi đều như 28/12d
NEMU_BIG_PX = 2_200_000                                                 # khung lớn hơn chừng này điểm ảnh (≈ 1080×2040) → lấy tối đa 30 khung/giây
_NEMU = {"ok": None, "why": "", "dll": None, "root": "", "path": "", "lock": threading.Lock(), "h": {}}


def _nemu_roots():
    """Các thư mục cài MuMu có thể có (conf MUMU_DIR → chỗ phonectl dò được lần trước → chỗ cài mặc định)."""
    out = [C.get("MUMU_DIR", ""), os.environ.get("MUMU_DIR", "")]
    try:
        with open(os.path.join(B, "redroid", "mumu_dir.txt"), encoding="utf-8") as f: out.append(f.read().strip())
    except OSError: pass
    for dr in ("C", "D", "E"):
        for sub in (r"\Program Files\Netease\MuMuPlayer", r"\Program Files\Netease\MuMuPlayer-12.0", r"\Program Files\Netease\MuMu Player 12",
                    r"\Program Files\MuMuPlayerGlobal-12.0", r"\Program Files\Netease\MuMuPlayerGlobal-12.0", r"\Program Files\Netease\MuMu"):
            out.append(dr + ":" + sub)
    res = []
    for d in out:
        d = (d or "").strip().strip('"').rstrip("\\/")
        if d and os.path.basename(d).lower() in ("shell", "nx_main"): d = os.path.dirname(d)
        if d and d not in res: res.append(d)
    return res


def _nemu_dll_in(root):
    c = [os.path.join(root, "nx_main", "sdk", NEMU_DLL), os.path.join(root, "shell", "sdk", NEMU_DLL)]
    try:
        nd = os.path.join(root, "nx_device")
        c += [os.path.join(nd, x, "shell", "sdk", NEMU_DLL) for x in sorted(os.listdir(nd), reverse=True)]
    except OSError: pass
    return next((x for x in c if os.path.isfile(x)), "")


def _nemu_bench():
    """Card NVIDIA nén đủ nhanh không: nén thử 30 rồi 150 khung 720×1280 RGBA (lật dọc như khung MuMu), lấy hiệu 2 lần → tốc độ nén thật,
       không tính thời gian bật ffmpeg (Windows 10 1511 bật chậm). Phải ≥ NEMU_BENCH_FPS khung/giây.
       Card kẹt xung (win55 12/12: 139 MHz) nén chậm hơn MuMu vẽ → hình còn tệ hơn scrcpy. "" = đạt · khác = lý do không dùng."""
    if ALWAYS_CPU: return "STREAM_CPU=1 (ép nén CPU)"
    try:
        ensure_ffmpeg()
        ff = nvenc_ff()                                    # 28/12c: driver NVIDIA cũ → FFmpeg 4.4
        pre = nvenc_preset()                               # 28/12b: hỏi preset TRƯỚC khi bấm giờ (lần đầu ffmpeg chạy thử riêng)
        def run(n):
            t0 = time.perf_counter()
            r = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "testsrc2=s=720x1280:r=60", "-frames:v", str(n),
                                "-vf", "format=rgba,vflip", "-c:v", "h264_nvenc", "-preset", pre, "-tune", "ull", "-zerolatency", "1",
                                "-rc", "cbr", "-b:v", "3000k", "-f", "null", "-"], capture_output=True, timeout=60, creationflags=NOWIN)
            return time.perf_counter() - t0, r
        t1, r = run(30)
        if r.returncode != 0: return "card không nén được: " + _ff_err(r.stderr)[:120]
        t2, r = run(150)
        if r.returncode != 0: return "card không nén được: " + _ff_err(r.stderr)[:120]
        fps = 120.0 / max(t2 - t1, 0.001)
        if fps < NEMU_BENCH_FPS: return f"card nén chậm ({fps:.0f} khung/giây 720×1280, cần ≥ {NEMU_BENCH_FPS:.0f})"
        log(f"  bộ vẽ MuMu: card nén thử 720×1280 được {min(fps, 9999):.0f} khung/giây (bật ffmpeg {t1:.2f} giây)")
        return ""
    except Exception as e:
        return "thử nén lỗi " + repr(e)[:100]


def nemu_lib():
    """Thư viện lấy hình của MuMu (nạp + thử card 1 lần rồi nhớ). None = không dùng được (lý do: _NEMU["why"])."""
    if _NEMU["ok"] is None:
        with _NEMU["lock"]:
            if _NEMU["ok"] is None:
                ok, why = False, ""
                try:
                    dll = root = ""
                    for r in _nemu_roots():
                        dll = _nemu_dll_in(r)
                        if dll: root = r; break
                    if not WIN: why = "không phải Windows"
                    elif not dll: why = "không thấy " + NEMU_DLL
                    else:
                        lib = ctypes.CDLL(dll)
                        lib.nemu_connect.argtypes = [ctypes.c_wchar_p, ctypes.c_int]; lib.nemu_connect.restype = ctypes.c_int
                        lib.nemu_disconnect.argtypes = [ctypes.c_int]; lib.nemu_disconnect.restype = None
                        lib.nemu_capture_display.argtypes = [ctypes.c_int, ctypes.c_uint, ctypes.c_int, ctypes.POINTER(ctypes.c_int),
                                                             ctypes.POINTER(ctypes.c_int), ctypes.c_void_p]
                        lib.nemu_capture_display.restype = ctypes.c_int
                        _NEMU.update(dll=lib, root=root, path=dll)
                        why = _nemu_bench(); ok = not why
                except Exception as e:
                    ok, why = False, repr(e)[:160]
                _NEMU.update(ok=ok, why=why)
                log(f"✓ lấy hình MuMu thẳng từ bộ vẽ ({_NEMU['path']}) + nén NVENC" if ok else f"lấy hình MuMu từ bộ vẽ: không dùng ({why})")
    return _NEMU["dll"] if _NEMU["ok"] else None


def nemu_acquire(idx):
    """Số nối tới máy MuMu số idx. Thư viện trả CÙNG số nối cho cùng 1 máy và ngắt 1 lần là mất cho mọi bên → dùng chung + đếm người dùng."""
    lib = nemu_lib()
    if lib is None: return 0
    with _NEMU["lock"]:
        e = _NEMU["h"].get(idx)
        if e: e[1] += 1; return e[0]
        try: h = int(lib.nemu_connect(_NEMU["root"], int(idx)) or 0)
        except Exception: h = 0
        if h: _NEMU["h"][idx] = [h, 1]
        return h


def nemu_release(idx, h, bad=False):
    """Trả số nối. bad = nối đã hỏng (máy tắt / khởi động lại) → bỏ khỏi bảng (lần sau nối mới), không ngắt (bên khác còn giữ cùng số)."""
    with _NEMU["lock"]:
        e = _NEMU["h"].get(idx)
        if not e or e[0] != h: return
        e[1] -= 1
        if bad: _NEMU["h"].pop(idx, None); return
        if e[1] > 0: return
        _NEMU["h"].pop(idx, None)
    try: _NEMU["dll"].nemu_disconnect(h)
    except Exception: pass


def nemu_idx(name):
    """Số máy MuMu của máy tên name (phones.json: idx · thiếu thì suy từ cổng adb 16384 + 32 × số máy). Không rõ → None."""
    rec = (phones_local() or {}).get(name) or {}
    if _mumu_port(rec.get("port")) is False: return None          # 28/12h: máy mang cổng không phải kiểu MuMu → không đoán số máy MuMu
    try: return int(str(rec.get("idx")).strip())
    except (TypeError, ValueError): pass
    try:
        p = int(rec.get("port") or 0)
        if p >= 16384 and (p - 16384) % 32 == 0: return (p - 16384) // 32
    except (TypeError, ValueError): pass
    return None


def _mumu_port(p):
    """28/12h: cổng adb kiểu MuMu (16384 + 32·n)? None = không ghi / không đọc được (không phải bằng chứng gì)."""
    try: p = int(str(p).strip())
    except (TypeError, ValueError): return None
    if p <= 0: return None
    return p >= 16384 and (p - 16384) % 32 == 0


def _emu_is_mumu():
    """28/12g/h · #114: máy chủ này chạy MuMu? conf ghi EMU thì theo conf. Không ghi (phonectl tự dò — win54 / win82 / win83 …) → là MuMu
       trừ khi phones.json có máy mang cổng adb KHÔNG phải kiểu MuMu (MEmu 21503 + 10·n · LDPlayer 5555 + 2·n). 28/12g đòi thêm
       redroid/mumu_dir.txt + mọi máy phải có cổng → win82 (có dòng máy chưa có cổng) bị lùi về scrcpy. Chặn nhầm máy ở từng máy:
       nemu_idx() không trả số máy cho máy mang cổng lạ → máy đó lấy hình bằng scrcpy."""
    e = (C.get("EMU") or "").strip().lower()
    if e: return e == "mumu"
    for rec in (phones_local() or {}).values():
        if isinstance(rec, dict) and _mumu_port(rec.get("port")) is False: return False
    return True


def _frame_same(x, y):
    """28/12e: 2 khung giống hệt từng byte (so theo khối 8 byte — ~0,3 ms cho khung 720×1280)."""
    try:
        if x.shape != y.shape: return False
        if x.nbytes % 8 == 0 and x.flags.c_contiguous and y.flags.c_contiguous:
            import numpy as np
            return bool(np.array_equal(x.reshape(-1).view(np.uint64), y.reshape(-1).view(np.uint64)))
        import numpy as np
        return bool(np.array_equal(x, y))
    except Exception:
        return False


class NemuSource:
    """28/12a · #114: KHUNG MỚI NHẤT lấy thẳng từ bộ vẽ của MuMu (nemu_capture_display) — cùng cách dùng như WindowSource / GdiSource.
       Khung RGBA, hàng DƯỚI cùng trước → bộ nén nhận thẳng rgba + lật dọc (pix_fmt / vflip) — không tốn đổi màu trên CPU.
       28/12e: sparse — chỉ báo khung mới khi màn ĐỔI (đứng yên: nhắc lại mỗi NEMU_KEEP_S) → bộ nén không nạp lại khung cũ đều đặn
       (28/12c–d: màn đứng yên vẫn ~3 Mbps → mạng yếu bị hạ hình, 4G tốn dữ liệu, chạm → hình chậm hơn)."""
    pix_fmt = "rgba"; vflip = True

    def __init__(self, name, fps=60):
        self.name, self.latest, self.n, self.size_change = name, None, 0, None
        self.cond = threading.Condition(); self.stopping = False; self.closed = False
        try: self.fps = max(5, min(int(fps or 60), 60))
        except (TypeError, ValueError): self.fps = 60
        self.rate = self.fps; self.idx = None; self.h = 0; self.fw = self.fh = self.cw = self.ch = 0; self.err = ""
        self.sparse = NEMU_KEEP_S > 0; self._pub_t = 0.0; self.n_same = 0
        self.chg = collections.deque(maxlen=240); self.t2f = collections.deque(maxlen=20); self._touch_t = 0.0   # 28/12f: đo trong máy chủ

    def mark_touch(self):
        """28/12f: khách vừa đặt ngón (lệnh chạm DOWN tới máy chủ) → đo tới khung ĐỔI đầu tiên (trễ máy ảo: Android vẽ + bộ vẽ MuMu + lấy khung)."""
        if not self._touch_t: self._touch_t = time.perf_counter()

    def diag(self):
        """28/12f (chỉ admin): khung ĐỔI / giây trong 2 giây qua · chạm → khung đổi (ms, trung vị 20 lần gần nhất)."""
        now = time.perf_counter(); n = sum(1 for t in self.chg if now - t <= 2.0)
        t2 = sorted(self.t2f)
        return {"uf": round(n / 2.0, 1), "t2f": (int(t2[len(t2) // 2]) if t2 else None)}

    def set_rate(self, fps):
        """Số khung / giây bộ nén cần (≤ FPS của máy) — lấy nhanh hơn chỉ tốn CPU."""
        try: self.rate = max(5, min(int(fps or self.fps), self.fps))
        except (TypeError, ValueError): pass

    def cap_rate(self):
        """28/12d: số lần lấy khung / giây. Bộ nén nạp đều `rate` khung, lấy gấp NEMU_OVER lần (≤ 60) → khung nạp vào cũ tối đa ~1/(2·rate) giây
           thay vì 1/rate (đo win38: chạm → hình chậm hơn máy thật ~40 ms). Khung lớn (> NEMU_BIG_PX) giữ đúng `rate` (mỗi lần chụp ~15 MB)."""
        if self.fw * self.fh > NEMU_BIG_PX: return self.rate
        return max(self.rate, min(60, int(round(self.rate * NEMU_OVER))))

    def open(self):
        import numpy as np
        self.np = np
        lib = nemu_lib()
        if lib is None: raise CaptureBlocked("không dùng được bộ vẽ MuMu (" + (_NEMU["why"] or "?") + ")")
        idx = nemu_idx(self.name)
        if idx is None: raise CaptureBlocked("không rõ số máy MuMu của " + self.name)
        h = nemu_acquire(idx)
        if not h: raise CapGone("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
        self.idx, self.h = idx, h
        w, hh = ctypes.c_int(), ctypes.c_int()
        try: r = lib.nemu_capture_display(h, 0, 0, ctypes.byref(w), ctypes.byref(hh), None)
        except Exception as e: r, self.err = -1, repr(e)[:80]
        if r != 0 or w.value < 64 or hh.value < 64:      # máy đang tắt / đang khởi động lại (đo: mã 1, 0×0) → như cửa sổ đóng: Android chưa lên
            self.h = 0; nemu_release(idx, h, bad=True)   # thì báo khách chờ, Android đã chạy mà bộ vẽ không trả hình → scrcpy (WGC_BAD_MIN)
            raise CapGone("OFFLINE", "Máy đang tắt hoặc đang khởi động lại — chờ ít giây rồi mở lại.")
        self.fw, self.fh = w.value, hh.value
        self.cw, self.ch = self.fw & ~1, self.fh & ~1
        if self.fw * self.fh > NEMU_BIG_PX:              # máy 1440×2560 / 1080×2400: khung 10–15 MB → tối đa 30 khung/giây (cách cũ 2K ~18)
            self.fps = min(self.fps, 30); self.rate = min(self.rate, self.fps)
        threading.Thread(target=self._run, daemon=True).start()
        t0 = time.time()
        with self.cond:
            while self.latest is None and time.time() - t0 < 4 and not self.closed and not self.stopping:
                self.cond.wait(0.2)
        if self.latest is None:
            stopping = self.stopping
            self.stop()
            if stopping: raise Deny("OFFLINE", MSG_NOWIN)
            raise CaptureBlocked("bộ vẽ MuMu không ra khung" + (f" ({self.err})" if self.err else ""))
        if _is_black(self.latest):                      # như WGC: đen 2 giây liền → lấy hình thẳng từ Android (đen thật thì scrcpy cũng ra đen)
            t2 = time.time()
            with self.cond:
                while _is_black(self.latest) and time.time() - t2 < 2.0 and not self.closed and not self.stopping:
                    self.cond.wait(0.25)
            if _is_black(self.latest) and not self.closed and not self.stopping:
                self.stop()
                raise CaptureBlocked("bộ vẽ MuMu chỉ ra hình đen")
        return self.cw, self.ch

    def _run(self):
        lib, np = _NEMU["dll"], self.np
        w, hh = ctypes.c_int(), ctypes.c_int(); bad = 0; size = self.fw * self.fh * 4
        try:
            while not self.stopping:
                t0 = time.perf_counter()
                a = np.empty((self.fh, self.fw, 4), np.uint8)
                try: r = lib.nemu_capture_display(self.h, 0, size, ctypes.byref(w), ctypes.byref(hh), a.ctypes.data)
                except Exception as e: r, self.err = -1, repr(e)[:80]
                if r == 0 and (w.value, hh.value) == (self.fw, self.fh):
                    bad = 0; self.size_change = None
                    if (self.cw, self.ch) != (self.fw, self.fh): a = a[:self.ch, :self.cw].copy()
                    now = time.perf_counter()
                    same = self.sparse and self.latest is not None and _frame_same(a, self.latest)
                    if same and now - self._pub_t < NEMU_KEEP_S:
                        self.n_same += 1                  # 28/12e: màn không đổi → không báo khung mới (bộ nén không nạp lại)
                    else:
                        self._pub_t = now
                        if not same:
                            self.chg.append(now)
                            if self._touch_t:
                                dt = now - self._touch_t; self._touch_t = 0.0
                                if dt < 1.0: self.t2f.append(dt * 1000)
                        with self.cond:
                            self.latest = a; self.n += 1; self.cond.notify_all()
                else:
                    if r != 0:
                        try: r2 = lib.nemu_capture_display(self.h, 0, 0, ctypes.byref(w), ctypes.byref(hh), None)
                        except Exception: r2 = -1
                    else: r2 = 0
                    if r2 == 0 and w.value >= 64 and hh.value >= 64 and (w.value, hh.value) != (self.fw, self.fh):
                        self.size_change = (w.value, hh.value, time.time()); time.sleep(0.1); continue   # xoay máy → phiên bật lại bộ lấy hình
                    bad += 1
                    if bad >= 10:                       # ~0,5 giây liền lỗi (máy tắt / khởi động lại / MuMu đóng nối) → phiên mở lại
                        if not self.err: self.err = f"mã {r}"
                        self.closed = True; break
                    time.sleep(0.05); continue
                d = 1.0 / max(self.cap_rate(), 1) - (time.perf_counter() - t0)
                if d > 0: time.sleep(d)
        except Exception as e:
            if not self.stopping: log(f"  {self.name}: lỗi lấy hình bộ vẽ MuMu: {e!r}"); self.closed = True
        finally:
            h, self.h = self.h, 0
            if h: nemu_release(self.idx, h, bad=self.closed and not self.stopping)
            with self.cond: self.cond.notify_all()

    def resized(self):
        s = self.size_change
        return bool(s and time.time() - s[2] < 2 and abs(s[0] - self.fw) + abs(s[1] - self.fh) > 6)

    def stop(self):
        self.stopping = True                            # luồng lấy hình tự trả số nối khi thoát (finally)
        with self.cond: self.cond.notify_all()

_VMODE = {"v": None}
def video_mode():
    """Cách lấy hình: wgc (Windows Graphics Capture, Windows 10 1903+) · scrcpy (lấy THẲNG từ Android) · gdi (PrintWindow) · fake (chạy thử).
       Mặc định: wgc nếu Windows có, không thì scrcpy (PrintWindow chỉ ra màn đen với MEmu). Ép: CAPTURE=scrcpy | gdi | wgc trong cloudphone.conf."""
    if _VMODE["v"] is None:
        c = (C.get("CAPTURE") or "").strip().lower()
        if (_NEMU["ok"] is None and _NEMU["lock"].locked() and NEMU_ON and not SELFTEST and WIN and c in ("", "scrcpy", "nemu")
                and (C.get("EMU") or "").strip().lower() in ("", "mumu")):
            return "scrcpy"        # 28/12c: luồng nền đang thử card / tải FFmpeg 4.4 → phiên này dùng scrcpy, KHÔNG nhớ (phiên sau hỏi lại)
        if SELFTEST or not WIN: v = "scrcpy" if c == "scrcpy" else "fake"
        elif emu_none(C): v = "scrcpy"
        elif c == "scrcpy" and NEMU_ON and _emu_is_mumu() and nemu_lib() is not None:
            v = "nemu"     # 28/12b · #114: cài máy chủ MuMu (setup.ps1 / may-moi.ps1) luôn ghi sẵn CAPTURE=scrcpy → vẫn dùng bộ vẽ MuMu; tắt: STREAM_NEMU=0
                           # 28/12g/h: conf không ghi EMU (phonectl tự dò ra MuMu) cũng dùng — _emu_is_mumu()
        elif c in ("scrcpy", "gdi"): v = c
        elif c == "nemu": v = "nemu" if nemu_lib() is not None else ("wgc" if wgc_ok() else "scrcpy")     # 28/12a: ép bộ vẽ MuMu (lỗi → như cũ)
        # 17/11a: máy chủ LDPlayer (EMU=ld) không ghi CAPTURE → lấy thẳng từ Android. Quay cửa sổ LDPlayer: quảng cáo LDPlayer lọt vào
        # hình của khách (win1 13/11) + Windows có thể đóng phiên quay ngay → khách mở máy chỉ thấy OFFLINE (win8 17/11). Ép quay cửa sổ: CAPTURE=wgc
        elif c != "wgc" and (C.get("EMU") or "").strip().lower() == "ld": v = "scrcpy"
        else:
            v = "wgc" if wgc_ok() else "scrcpy"
            # 28/12a · #114: Windows không có WGC (10 1511) + máy chủ MuMu → lấy thẳng từ bộ vẽ MuMu + nén NVENC (trước: scrcpy nén phần mềm 12–20 khung/giây)
            # 28/12h: nhánh này giữ điều kiện cũ (EMU trống / mumu) — 28/12g đổi sang _emu_is_mumu() làm win82 lùi về scrcpy; máy mang cổng lạ
            #         đã được nemu_idx() chặn riêng từng máy
            if (v == "scrcpy" and c != "wgc" and NEMU_ON and (C.get("EMU") or "").strip().lower() in ("", "mumu")
                    and nemu_lib() is not None): v = "nemu"
        _VMODE["v"] = v
        log("cách lấy hình: " + {"wgc": "quay cửa sổ giả lập (Windows Graphics Capture)", "scrcpy": "lấy thẳng từ Android (scrcpy-server mã hoá H.264 trong máy)",
                                  "nemu": "lấy thẳng từ bộ vẽ MuMu (external_renderer_ipc) + nén NVENC",
                                  "gdi": "quay cửa sổ bằng PrintWindow", "fake": "hình giả (chạy thử)"}[v])
    return _VMODE["v"]


def _boot_probe():
    """28/12c: lúc bật dịch vụ — thử NVENC (driver NVIDIA cũ → tải FFmpeg 4.4) rồi chọn + ghi nhật ký cách lấy hình. Chạy nền: máy chủ nhận
       khách ngay; phiên mở trong lúc đang thử dùng scrcpy (video_mode không nhớ kết quả tạm)."""
    try:
        if not emu_none(C) and not ALWAYS_CPU:
            with _NEMU["lock"]:                          # giữ khoá bộ vẽ MuMu suốt lúc thử / tải → phiên mở giữa chừng không chờ
                nvenc_ff()
        video_mode()
    except Exception as e:
        log(f"  thử card / cách lấy hình lỗi: {e!r}")


def make_source(name, fps=60):
    """Bộ quay hình cho 1 máy: Windows Graphics Capture (Windows 10 1903+) · PrintWindow (Windows cũ) · hình giả (chạy thử)."""
    if emu_none(C): raise RuntimeError("EMU=none: không quay cửa sổ giả lập (máy thật dùng scrcpy)")
    if SELFTEST or not WIN: return FakeSource(name)
    if video_mode() == "nemu": return NemuSource(name, fps)          # 28/12a · #114
    return WindowSource(name) if wgc_ok() else GdiSource(name, fps)


class FakeSource:
    """Nguồn hình giả (chạy thử trên Linux / không có giả lập)."""
    def __init__(self, name, w=540, h=960):
        self.name, self.cw, self.ch, self.latest, self.n, self.closed = name, w, h, None, 0, False
        self.cond = threading.Condition(); self.stopping = False; self.size_change = None

    def open(self):
        import numpy as np
        self.np = np
        threading.Thread(target=self._run, daemon=True).start()
        with self.cond:
            while self.latest is None: self.cond.wait(0.1)
        return self.cw, self.ch

    def _run(self):
        np = self.np; t = 0
        base = np.zeros((self.ch, self.cw, 4), np.uint8)
        base[..., 0] = np.linspace(40, 200, self.cw, dtype=np.uint8)[None, :]
        base[..., 1] = np.linspace(30, 120, self.ch, dtype=np.uint8)[:, None]
        while not self.stopping:
            f = base.copy(); y = (t * 7) % (self.ch - 40)
            f[y:y + 40, :, :3] = 255
            with self.cond:
                self.latest = f; self.n += 1; self.cond.notify_all()
            t += 1; time.sleep(1 / 60)

    def resized(self): return False
    def stop(self): self.stopping = True


# ================================================================ Nén hình: FFmpeg → RTP nội bộ → khung H.264
class _NvencSlots:
    def __init__(self): self.n = 0; self.lock = threading.Lock()
    def take(self):
        with self.lock:
            lim = NVENC_MAX if (C.get("NVENC_MAX") or not _FFNV["legacy"]) else min(NVENC_MAX, 3)   # 28/12c: driver < 530 → GeForce chỉ 3 phiên NVENC
            if self.n >= lim: return False
            self.n += 1; return True
    def give(self):
        with self.lock: self.n = max(0, self.n - 1)
    def room(self):
        with self.lock:
            lim = NVENC_MAX if (C.get("NVENC_MAX") or not _FFNV["legacy"]) else min(NVENC_MAX, 3)   # 01/01r5 · #162: cùng cách tính lim như take()
            return self.n < lim


NVENC = _NvencSlots()
_nvenc_broken = {"until": 0}
_NV_PRE = {"v": None, "retry": 0.0, "lock": threading.Lock()}


def nvenc_preset():
    """16/11c: preset NVENC. Lần đầu thử NVENC_PRESET (mặc định p4 — nén đẹp hơn p1 rõ khi lướt, card vẫn dư sức) bằng 5 khung giả;
       ffmpeg / card / driver không nhận → p1 như cũ (10 phút sau thử lại: lúc thử có thể card đang đủ phiên)."""
    v = _NV_PRE["v"]
    if v and (v != "p1" or NVENC_PRESET == "p1" or time.time() < _NV_PRE["retry"]): return v
    if WIN and not ALWAYS_CPU and _FFNV["v"] is None:
        nvenc_ff(wait=False); return v or "p1"           # 28/12c: chưa biết dùng FFmpeg nào (đang thử / tải nền) → p1, chưa nhớ
    with _NV_PRE["lock"]:
        v = _NV_PRE["v"]
        if v and (v != "p1" or NVENC_PRESET == "p1" or time.time() < _NV_PRE["retry"]): return v
        ok = NVENC_PRESET == "p1"
        if not ok:
            try:
                r = subprocess.run([nvenc_ff(wait=False), "-hide_banner", "-loglevel", "error", "-f", "lavfi", "-i", "color=c=gray:s=320x240:r=30", "-frames:v", "5",
                                    "-c:v", "h264_nvenc", "-preset", NVENC_PRESET, "-tune", "ull", "-zerolatency", "1", "-rc", "cbr",
                                    "-b:v", "500k", "-f", "null", "-"], capture_output=True, timeout=20, creationflags=NOWIN)
                ok = r.returncode == 0
                if not ok: log(f"  NVENC preset {NVENC_PRESET} không chạy được ({(r.stderr or b'').decode('utf-8', 'replace').strip()[-120:]}) → dùng p1, 10 phút sau thử lại")
            except Exception as e:
                log(f"  NVENC preset {NVENC_PRESET}: thử lỗi {e!r} → dùng p1")
        _NV_PRE["v"] = NVENC_PRESET if ok else "p1"; _NV_PRE["retry"] = time.time() + 600
        if ok and NVENC_PRESET != "p1": log(f"  NVENC: dùng preset {NVENC_PRESET} (đẹp hơn p1 khi lướt)")
        return _NV_PRE["v"]


class Encoder:
    """Mỗi phiên xem 1 bộ nén. Trả từng KHUNG (access unit) qua on_au(bytes|None, key, cfg, pts_us) — None = mất khung (chờ khung khoá)."""
    def __init__(self, src, out_w, out_h, fps, kbps, on_au, cpu=False):
        self.src, self.ow, self.oh, self.fps, self.kbps, self.on_au = src, out_w, out_h, fps, kbps, on_au
        self.cpu = cpu or ALWAYS_CPU or time.time() < _nvenc_broken["until"]
        self.proc = None; self.sock = None; self.alive = False; self.slot = False; self.stopped = False
        self.lock = threading.Lock()
        self.enc = "x264" if self.cpu else "nvenc"; self.frames_in = 0; self.started = 0.0

    def _cmd(self, rtp_port):
        sw, sh, fps, k = self.src.cw, self.src.ch, self.fps, self.kbps
        ff = nvenc_ff(wait=False) if self.enc == "nvenc" else FF      # 28/12c: driver NVIDIA cũ → bộ nén NVENC chạy FFmpeg 4.4
        cmd = [ff, "-hide_banner", "-loglevel", "error", "-y",
               "-f", "rawvideo", "-pix_fmt", getattr(self.src, "pix_fmt", "bgra"), "-s", f"{sw}x{sh}", "-framerate", str(fps), "-i", "-"]
        vf = ["vflip"] if getattr(self.src, "vflip", False) else []      # 28/12a: khung bộ vẽ MuMu (NemuSource) hàng dưới cùng trước
        if (self.ow, self.oh) != (sw, sh): vf.append(f"scale={self.ow}:{self.oh}:flags=area")      # 16/11c: area (trước fast_bilinear) → chữ nét, ít răng cưa khi cuộn
        gop = str(max(int(fps * KEY_S * key_every(k)), 15))     # khung khoá mỗi ~1 giây (bitrate rất thấp: 2 giây): mạng chập chờn → hình hồi lại nhanh
        buf = f"{max(int(k * VBV_S) if VBV_S > 0 else k * 6 // max(fps, 1), min(250, max(96, k // 2)))}k"   # bộ đệm ~6 khung — nhỏ = ít trễ (STREAM_VBV_S để thử to hơn)
        if self.enc == "nvenc":
            if vf: cmd += ["-vf", ",".join(vf)]
            cmd += ["-c:v", "h264_nvenc", "-preset", nvenc_preset(), "-tune", "ull", "-zerolatency", "1", "-delay", "0", "-rc", "cbr",
                    "-spatial-aq", "1", "-aq-strength", "8",
                    "-profile:v", "baseline", "-bf", "0", "-g", gop, "-forced-idr", "1", "-strict_gop", "1",
                    "-b:v", f"{k}k", "-maxrate", f"{k}k", "-bufsize", buf]
        else:
            vf.append("format=yuv420p")
            cmd += ["-vf", ",".join(vf), "-c:v", "libx264", "-preset", X264_PRESET, "-tune", "zerolatency", "-profile:v", "baseline",
                    "-threads", "1", "-x264-params", f"sliced-threads=0:keyint={gop}:min-keyint={gop}:scenecut=0:bframes=0:rc-lookahead=0:sync-lookahead=0:repeat-headers=1",
                    "-b:v", f"{k}k", "-maxrate", f"{k}k", "-bufsize", buf]
        cmd += ["-an", "-bsf:v", "dump_extra=freq=keyframe", "-f", "rtp", "-rtpflags", "skip_rtcp", "-payload_type", "96",
                f"rtp://127.0.0.1:{rtp_port}?pkt_size=1300"]
        return cmd

    def start(self):
        with self.lock:
            if self.stopped: return
            if self.enc == "nvenc":
                if not NVENC.take(): self.enc = "x264"
                else: self.slot = True
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try: self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 8 * 1024 * 1024)
            except OSError: pass
            self.sock.bind(("127.0.0.1", 0)); self.sock.settimeout(0.5)
            port = self.sock.getsockname()[1]
            self.proc = subprocess.Popen(self._cmd(port), stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                                         creationflags=NOWIN, bufsize=0)
            self.alive = True; self.started = time.time()
        threading.Thread(target=self._feed, daemon=True).start()
        threading.Thread(target=self._rtp, daemon=True).start()
        threading.Thread(target=self._errlog, daemon=True).start()

    def _errlog(self):
        p = self.proc; lines = []
        try:
            for ln in iter(p.stderr.readline, b""):
                s = ln.decode("utf-8", "replace").strip()
                if s: lines.append(s)
        except Exception: pass
        if not self.stopped and lines: log(f"  [ffmpeg {self.enc}] " + " | ".join(lines[-3:])[:300])

    def _feed(self):
        """Gửi đều đặn KHUNG MỚI NHẤT vào bộ nén (không xếp hàng khung cũ → không trễ dồn)."""
        step = 1.0 / self.fps; nxt = time.perf_counter(); last_n = -1; src = self.src; p = self.proc
        sparse = bool(getattr(src, "sparse", False))
        try:
            while self.alive and p.poll() is None:
                with src.cond:
                    if src.n == last_n and not src.stopping: src.cond.wait(step)
                    if sparse and src.n == last_n and not src.stopping: continue    # 28/12e: nguồn chỉ báo khi màn đổi → không nạp lại khung cũ
                    buf, last_n = src.latest, src.n
                if buf is None or src.stopping: 
                    if src.stopping: break
                    continue
                if sparse and time.perf_counter() - nxt > step: nxt = time.perf_counter()     # vừa nghỉ (màn đứng yên) → nạp NGAY, không dồn khung
                mv = memoryview(buf).cast("B")
                while mv:
                    n = p.stdin.write(mv)
                    if not n: raise BrokenPipeError
                    mv = mv[n:]
                self.frames_in += 1
                nxt += step; d = nxt - time.perf_counter()
                if d > 0: time.sleep(d)
                elif d < -0.25: nxt = time.perf_counter()
        except (BrokenPipeError, OSError, ValueError, AttributeError):
            pass

    def _rtp(self):
        """Ghép gói RTP (RFC 6184) thành từng khung H.264 Annex-B. Bit marker = hết khung → gửi NGAY (không chờ khung sau)."""
        SC = b"\x00\x00\x00\x01"; au = []; key = cfg = False; bad = False; last_seq = None; fu = None; sock = self.sock
        ptsm = PtsMap(); rprev = None; racc = 0                # 22/12a: pts theo nhãn RTP của ffmpeg (bộ nạp gửi ĐỀU n × 90000/fps), không theo giờ ra khung
        while self.alive:
            try: pkt, _ = sock.recvfrom(65536)
            except socket.timeout:
                if self.proc and self.proc.poll() is not None: break
                continue
            except OSError: break
            if len(pkt) < 13 or (pkt[0] >> 6) != 2: continue
            cc = pkt[0] & 0x0F; ext = pkt[0] & 0x10; pad = pkt[0] & 0x20
            marker = pkt[1] & 0x80; seq = (pkt[2] << 8) | pkt[3]; rts = (pkt[4] << 24) | (pkt[5] << 16) | (pkt[6] << 8) | pkt[7]
            off = 12 + 4 * cc
            if ext and len(pkt) >= off + 4: off += 4 + 4 * struct.unpack(">H", pkt[off + 2:off + 4])[0]
            end = len(pkt) - (pkt[-1] if pad else 0)
            pl = pkt[off:end]
            if last_seq is not None and seq != (last_seq + 1) & 0xFFFF: bad = True       # mất gói (hiếm, nội bộ) → bỏ khung, chờ khung khoá
            last_seq = seq
            if not pl: continue
            t = pl[0] & 0x1F
            if 1 <= t <= 23:
                au.append(SC + pl)
                if t == 5: key = True
                elif t in (7, 8): cfg = True
            elif t == 24:                                   # STAP-A
                i = 1
                while i + 2 <= len(pl):
                    n = (pl[i] << 8) | pl[i + 1]; i += 2
                    nal = pl[i:i + n]; i += n
                    if nal:
                        au.append(SC + nal); nt = nal[0] & 0x1F
                        if nt == 5: key = True
                        elif nt in (7, 8): cfg = True
            elif t == 28 and len(pl) >= 2:                  # FU-A
                s, e, nt = pl[1] & 0x80, pl[1] & 0x40, pl[1] & 0x1F
                if s: fu = bytearray(SC + bytes([(pl[0] & 0xE0) | nt])) + pl[2:]
                elif fu is not None: fu += pl[2:]
                else: bad = True
                if e and fu is not None:
                    au.append(bytes(fu)); fu = None
                    if nt == 5: key = True
            if marker:
                if au and not bad:
                    if rprev is not None:
                        d = (rts - rprev) & 0xFFFFFFFF
                        if d < 0x80000000: racc += d
                    rprev = rts
                    self.on_au(b"".join(au), key, cfg, ptsm.map(racc * 100 // 9 + 1))
                elif bad: self.on_au(None, False, False, 0)
                au = []; key = cfg = bad = False; fu = None

    def stop(self):
        """Tắt hẳn (an toàn khi gọi nhiều lần / gọi trước khi start chạy xong)."""
        with self.lock:
            self.stopped = True; self.alive = False
            p, s = self.proc, self.sock
        try:
            if p and p.poll() is None: p.kill()                 # tắt TRƯỚC rồi mới đóng ống (Windows: đóng ống đang ghi dở sẽ bị chờ)
        except Exception: pass
        try:
            if p and p.stdin: p.stdin.close()
        except Exception: pass
        try:
            if s: s.close()
        except Exception: pass
        with self.lock:
            if self.slot: NVENC.give(); self.slot = False

    def failed_early(self):
        return self.proc is not None and self.proc.poll() is not None and time.time() - self.started < 6 and not self.stopped


# ================================================================ Điều khiển: scrcpy-server 2.4 (chỉ điều khiển)
def real_hz_parse(txt):
    """06/12j: tần số quét CAO NHẤT màn hình hỗ trợ, đọc từ `dumpsys display` (các chế độ "fps=60.000004" · "refreshRate 120.0").
       0 = không đọc được."""
    vals = []
    for m in re.finditer(r"(?:\bfps=|refreshRate[ =:]+)([0-9]{2,3}(?:\.[0-9]+)?)", txt or ""):
        try: v = float(m.group(1))
        except ValueError: continue
        if 20.0 <= v <= 250.0: vals.append(v)
    return int(round(max(vals))) if vals else 0


def real_hz(serial):
    """06/12j: máy thật phát hình theo ĐÚNG màn hình máy (60 / 90 / 120 Hz), không khoá theo số FPS lúc thuê.
       Đo 1 lần (dumpsys display) rồi nhớ 6 giờ; đo hỏng → 0 (dùng FPS ghi ở máy như cũ), 10 phút sau đo lại."""
    v = _REAL_HZ.get(serial)
    if v and time.time() - v[1] < (6 * 3600 if v[0] else 600): return v[0]
    hz = 0
    try:
        code, out, err = adb(serial, "shell", "dumpsys display | grep -E 'fps=|refreshRate' | head -80", timeout=8)
        hz = real_hz_parse(out)
    except Exception:
        hz = 0
    hz = max(30, min(REAL_HZ_MAX, hz)) if hz else 0
    _REAL_HZ[serial] = (hz, time.time())
    if hz: log(f"  [hình {serial}] màn hình máy thật {hz} Hz → phát tối đa {hz} khung/giây")
    return hz


def adb(serial, *args, timeout=20):
    try:
        r = subprocess.run([ADB, "-s", serial, *args], capture_output=True, timeout=timeout, creationflags=NOWIN)
        return r.returncode, (r.stdout or b"").decode("utf-8", "replace"), (r.stderr or b"").decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return -1, "", "timeout"
    except FileNotFoundError:
        return -2, "", "no adb"


def ensure_jar():
    if os.path.isfile(JAR) and os.path.getsize(JAR) > 50000: return True
    try:
        log("tải scrcpy-server 2.4 (điều khiển chạm)…")
        req = urllib.request.Request(JAR_URL, headers={"User-Agent": "BlueRoblox"})
        data = urllib.request.urlopen(req, timeout=120).read()
        if len(data) < 50000: return False
        open(JAR + ".tmp", "wb").write(data); os.replace(JAR + ".tmp", JAR); return True
    except Exception as e:
        log("không tải được scrcpy-server:", e); return False


_devsize = {}
_devsize_warned = set()


def device_size(serial):
    """Kích thước màn hình Android theo hướng TỰ NHIÊN (wm size)."""
    c = _devsize.get(serial)
    if c and c[1] > time.time(): return c[0]
    code, out, _ = adb(serial, "shell", "wm", "size", timeout=10)
    size = None
    for pat in (r"Override size:\s*(\d+)x(\d+)", r"Physical size:\s*(\d+)x(\d+)"):      # cỡ 0x0 (MEmu Android 12 có lúc báo vậy) → bỏ qua
        m = re.search(pat, out)
        if m and int(m.group(1)) > 0 and int(m.group(2)) > 0: size = (int(m.group(1)), int(m.group(2))); break
    if size: _devsize[serial] = (size, time.time() + 600)
    elif serial not in _devsize_warned:
        _devsize_warned.add(serial); log(f"  [{serial}] wm size không dùng được: {' '.join(out.split())[:120] or '(trống)'}")
    return size


def device_size_cur(serial):
    """Cỡ màn hình ĐANG HIỆN (logic, theo hướng hiện tại) — đúng số scrcpy dùng để nhận cú chạm. dumpsys window displays: "cur=720x1280"."""
    code, out, _ = adb(serial, "shell", "dumpsys", "window", "displays", timeout=10)
    m = re.search(r"\bcur=(\d+)x(\d+)", out or "")
    if m and int(m.group(1)) > 0 and int(m.group(2)) > 0: return int(m.group(1)), int(m.group(2))
    return None


def adb_connect(serial):
    """Nối adb tới máy (giả lập mở adb TCP 127.0.0.1:cổng). Chưa nối thì adb báo "device … not found"."""
    if ":" not in serial: return
    try: subprocess.run([ADB, "connect", serial], capture_output=True, timeout=8, creationflags=NOWIN)
    except Exception: pass


_ADB_GONE = ("offline", "not found", "no devices", "unauthorized", "connection reset", "closed", "protocol fault")


def adb_ready(serial, wait=12.0):
    """Chờ adb thấy máy ở trạng thái "device". Máy vừa khởi động lại giao diện (cài app sẵn, đổi ảnh nền…) hoặc adb vừa nối lại
       → "offline" / "not found" vài giây: lệnh adb chạy lúc đó hỏng (push lỗi → chạm rơi xuống lệnh input chậm, hoặc mất hẳn).
       Quá nửa thời gian vẫn chưa được → ngắt + nối lại 1 lần (adb TCP hay kẹt "offline"). True = sẵn sàng."""
    if SELFTEST: return True
    t0 = time.time(); kicked = False
    while True:
        adb_connect(serial)
        code, out, _ = adb(serial, "get-state", timeout=5)
        if code == 0 and out.strip() == "device": return True
        if code == -2: return True                         # không có chương trình adb → không kết luận "máy không thấy" (lệnh sau tự báo lỗi thật)
        if time.time() - t0 >= wait: return False
        if not kicked and ":" in serial and time.time() - t0 > wait / 2:
            kicked = True
            try: subprocess.run([ADB, "disconnect", serial], capture_output=True, timeout=8, creationflags=NOWIN)
            except Exception: pass
        time.sleep(0.6)


def push_jar(serial):
    """Chép scrcpy-server vào máy (đã có đúng bản thì thôi). Máy đang "offline" → chờ adb sẵn sàng rồi thử lại 1 lần."""
    for i in range(2):
        code, out, err = adb(serial, "shell", "ls", "-l", JAR_DEV, timeout=10)
        if code == 0 and str(os.path.getsize(JAR)) in out: return
        if code == 0 or not any(w in (err or out).lower() for w in _ADB_GONE):
            code, out, err = adb(serial, "push", JAR, JAR_DEV, timeout=60)
            if code == 0: return
        gone = any(w in (err or out).lower() for w in _ADB_GONE)
        if i == 0 and gone and adb_ready(serial, 12): continue
        raise (AdbGone if gone else RuntimeError)("push: " + (err or out).strip()[-200:])


_CBV = {"ok": None, "t": 0.0, "lock": threading.Lock()}
_CBV_BAD = {}                                     # serial → lúc hết "cbvideo lỗi ở máy này" (dùng scrcpy tới lúc đó)
_CMD_BAD = {}                                     # 06/12g · serial → lúc hết "bản cbsec (lệnh K / B) không ra hình ở máy này" (dùng scrcpy gốc tới lúc đó)
_CMD_JAR = {}                                     # 06/12g · serial → đã chép bản cbsec vào máy (bật lại nhanh khỏi hỏi adb)
_CMD_SAID = {}                                    # 06/12g · serial → lúc đã ghi "CBCMD on" (6 giờ / lần)
_OVER_MEM = {}                                    # 22/12f · serial → (hệ số bù bitrate của bộ nén, lúc ghi)


def _md5_file(fp):
    try:
        with open(fp, "rb") as f: return hashlib.md5(f.read()).hexdigest()
    except OSError: return ""


def ensure_cbv():
    """27/11f: windows/cbvideo.jar trên máy chủ (tải từ GitHub nếu thiếu / sai md5 — md5 ghim ở CBV_FILE). True = dùng được.
       Tải hỏng → 10 phút sau mới thử lại (Android 9 tạm dùng scrcpy như cũ)."""
    if not A9_CBV or len(CBV_FILE[1]) != 32: return False
    fn, want = CBV_FILE; fp = os.path.join(RTC, fn)
    if _CBV["ok"] and os.path.isfile(fp): return True
    with _CBV["lock"]:
        if _md5_file(fp) == want: _CBV["ok"] = True; return True
        if _CBV["ok"] is False and time.time() - _CBV["t"] < 600: return False
        _CBV["t"] = time.time()
        for url, hdr in ((CBV_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                         (CBV_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r: d = r.read()
                if hashlib.md5(d).hexdigest() == want:
                    with open(fp + ".tmp", "wb") as f: f.write(d)
                    os.replace(fp + ".tmp", fp); _CBV["ok"] = True
                    log(f"cbvideo: đã tải {fn} ({len(d)} byte) — máy Android 9 lấy hình bằng cbvideo")
                    return True
            except Exception: pass
        _CBV["ok"] = False
        log(f"cbvideo: chưa tải được {fn} đúng bản (md5 {want[:8]}…) → Android 9 tạm lấy hình bằng scrcpy, 10 phút sau thử lại")
        return False


_CBL = {"ok": None, "t": 0.0, "lock": threading.Lock()}


def ensure_cbv_lib():
    """27/11h: windows/libcbenc-x86_64.so (openh264) trên máy chủ, md5 ghim ở CBV_LIB. False → cbvideo nén bằng MediaCodec (OMX) như 27/11g."""
    if CBV_ENC == "omx" or len(CBV_LIB[1]) != 32: return False
    fn, want = CBV_LIB; fp = os.path.join(RTC, fn)
    if _CBL["ok"] and os.path.isfile(fp): return True
    with _CBL["lock"]:
        if _md5_file(fp) == want: _CBL["ok"] = True; return True
        if _CBL["ok"] is False and time.time() - _CBL["t"] < 600: return False
        _CBL["t"] = time.time()
        for url, hdr in ((CBV_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                         (CBV_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r: d = r.read()
                if hashlib.md5(d).hexdigest() == want:
                    with open(fp + ".tmp", "wb") as f: f.write(d)
                    os.replace(fp + ".tmp", fp); _CBL["ok"] = True
                    log(f"cbvideo: đã tải {fn} ({len(d)} byte) — máy Android 9 nén bằng openh264")
                    return True
            except Exception: pass
        _CBL["ok"] = False
        log(f"cbvideo: chưa tải được {fn} đúng bản (md5 {want[:8]}…) → cbvideo nén bằng bộ nén của Android, 10 phút sau thử lại")
        return False


def _push_pinned(serial, fp, dev, what):
    for i in range(2):
        code, out, err = adb(serial, "shell", "ls", "-l", dev, timeout=10)
        if code == 0 and str(os.path.getsize(fp)) in out: return
        if code == 0 or not any(w in (err or out).lower() for w in _ADB_GONE):
            code, out, err = adb(serial, "push", fp, dev, timeout=60)
            if code == 0: return
        gone = any(w in (err or out).lower() for w in _ADB_GONE)
        if i == 0 and gone and adb_ready(serial, 12): continue
        raise (AdbGone if gone else RuntimeError)(f"push {what}: " + (err or out).strip()[-200:])


def push_cbv(serial, lib=False):
    """Chép cbvideo.jar (+ libcbenc.so nếu dùng openh264) vào máy — tên file có md5 → đúng bản thì thôi. Máy "offline" → chờ adb rồi thử lại."""
    _push_pinned(serial, os.path.join(RTC, CBV_FILE[0]), CBV_DEV, "cbvideo")
    if lib: _push_pinned(serial, os.path.join(RTC, CBV_LIB[0]), CBV_LIB_DEV, "libcbenc")


def cbv_ok_for(serial):
    """Máy này có nên lấy hình bằng cbvideo không (bật trong conf + chưa bị đánh dấu lỗi gần đây)."""
    return A9_CBV and _CBV_BAD.get(serial, 0) < time.time()


_SECF = {"ok": None, "t": 0.0, "lock": threading.Lock(), "bg": False}
_SEC = {}                                         # serial → {"t": lúc hỏi, "root": cách chạy root ("su -c" / "su 0 sh -c" / "") | None, "why": lý do}
_SEC_BAD = {}                                     # serial → lúc hết "cách mới lỗi ở máy này"
_SEC_SAID = {}                                    # (serial, việc) → lúc đã ghi nhật ký (mỗi việc 1 lần / 6 giờ)
_SEC_LOCK = threading.Lock()
_SEC_LOCKS = {}                                   # serial → khoá riêng (máy này hỏi thì máy khác không phải chờ)
_SEC_DMN = {}                                     # 04/12b · serial → (lúc thử adb root bật daemon cpsu gần nhất, được?)
_SEC_ST = {}                                      # 04/12b · serial → (lúc, tình trạng ngắn) — báo lên web: "on" · "plan" · "noroot" · "nouid" · "bad" · "dl" · "push" · "off"


def _sec_say(serial, key, msg):
    k = (serial, key)
    if time.time() - _SEC_SAID.get(k, 0.0) < SEC_BAD_S: return
    _SEC_SAID[k] = time.time(); log(msg)


def ensure_sec_files(wait=True):
    """scrcpy-server-cbsec + cpsu-su trên máy chủ (tải từ GitHub nếu thiếu / sai md5 — md5 ghim ở SEC_FILE / SU_FILE). Lỗi → 10 phút sau thử lại.
       wait=False: chưa có thì tải ở luồng nền rồi trả False ngay (khách đang mở máy không phải chờ tải)."""
    if not SEC_ON or len(SEC_FILE[1]) != 32: return False
    if _SECF["ok"] and all(os.path.isfile(os.path.join(RTC, f[0])) for f in SEC_FILES): return True
    if not wait:
        if all(_md5_file(os.path.join(RTC, fn)) == want for fn, want in SEC_FILES): _SECF["ok"] = True; return True
        if not _SECF["bg"]:
            _SECF["bg"] = True
            def bg():
                try: ensure_sec_files(True)
                finally: _SECF["bg"] = False
            threading.Thread(target=bg, daemon=True).start()
        return False
    with _SECF["lock"]:
        if _SECF["ok"] is False and time.time() - _SECF["t"] < 600: return False
        _SECF["t"] = time.time()
        for fn, want in SEC_FILES:
            fp = os.path.join(RTC, fn)
            if _md5_file(fp) == want: continue
            got = False
            for url, hdr in ((CBV_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                             (CBV_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
                try:
                    with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r: d = r.read()
                    if hashlib.md5(d).hexdigest() == want:
                        with open(fp + ".tmp", "wb") as f: f.write(d)
                        os.replace(fp + ".tmp", fp); got = True
                        log(f"hình app chặn chụp màn: đã tải {fn} ({len(d)} byte)")
                        break
                except Exception: pass
            if not got:
                _SECF["ok"] = False
                log(f"hình app chặn chụp màn: chưa tải được {fn} đúng bản (md5 {want[:8]}…) → như cũ, 10 phút sau thử lại")
                return False
        _SECF["ok"] = True
        return True


_CMDF = {"ok": False, "t": 0.0, "lock": threading.Lock(), "bg": False}


def ensure_cmd_file(wait=True):
    """06/12g: CHỈ file scrcpy-server-cbsec (lệnh K / B) trên máy chủ — KHÔNG phụ thuộc STREAM_SECURE / file cpsu (máy chủ máy thật win90 tắt
       màn ảo bảo mật vẫn dùng lệnh tại chỗ). Thiếu / sai md5 → tải từ GitHub (md5 ghim SEC_FILE); lỗi → 10 phút sau thử lại.
       wait=False: chưa có thì tải ở luồng nền rồi trả False ngay."""
    fn, want = SEC_FILE
    if len(want) != 32: return False
    fp = os.path.join(RTC, fn)
    if _CMDF["ok"] and os.path.isfile(fp): return True
    if _md5_file(fp) == want: _CMDF["ok"] = True; return True
    if not wait:
        if not _CMDF["bg"] and time.time() - _CMDF["t"] > 600:
            _CMDF["bg"] = True
            def bg():
                try: ensure_cmd_file(True)
                finally: _CMDF["bg"] = False
            threading.Thread(target=bg, daemon=True).start()
        return False
    with _CMDF["lock"]:
        if _md5_file(fp) == want: _CMDF["ok"] = True; return True
        if time.time() - _CMDF["t"] < 600: return False
        _CMDF["t"] = time.time()
        for url, hdr in ((CBV_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                         (CBV_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=60) as r: d = r.read()
                if hashlib.md5(d).hexdigest() == want:
                    with open(fp + ".tmp", "wb") as f: f.write(d)
                    os.replace(fp + ".tmp", fp); _CMDF["ok"] = True
                    log(f"lệnh tại chỗ cho bộ nén: đã tải {fn} ({len(d)} byte)")
                    return True
            except Exception: pass
        log(f"lệnh tại chỗ cho bộ nén: chưa tải được {fn} đúng bản (md5 {want[:8]}…) → scrcpy gốc, 10 phút sau thử lại")
        return False


def scrcpy_short_args(serial):
    """05/12: máy thật cắm USB (không phải máy ảo 127.0.0.1:… / emulator-… / localhost:…) → dùng đối số scrcpy rút gọn."""
    sr = str(serial or "")
    return bool(sr) and not sr.startswith(("127.0.0.1:", "localhost:", "emulator-", "[::1]:"))


SCRCPY_ARGS_MAX = 255      # 05/12: S10 (Android 12) đo thật: 245 / 255 byte chạy, 265 sập "stack corruption detected"


def scrcpy_short_cmd(jar, scid, max_size, fps, kbps, iframe=1.0, decl=0):
    """05/12: lệnh scrcpy-server 2.4 RÚT GỌN cho điện thoại thật — chỉ ghi tuỳ chọn KHÁC mặc định (video / codec h264 / gửi meta… là mặc
       định). cleanup=false: không thì server TỰ XOÁ file jar sau lần chạy đầu. Phần đối số sau CLASSPATH=… phải ≤ SCRCPY_ARGS_MAX byte."""
    v = round(float(iframe), 2)
    iv = f"i-frame-interval={int(v)}" if v >= 1 and v == int(v) else f"i-frame-interval:float={v:g}"      # 22/12d: số chẵn → bớt 6 byte (đối số dài quá là sập)
    if int(decl or 0) > 0: iv += f",frame-rate={int(decl)}"                 # 05/12b
    args = (f"app_process / com.genymobile.scrcpy.Server 2.4 scid={int(scid) & 0xFFFFFFFF:08x} log_level=warn "
            "audio=false control=false tunnel_forward=true send_device_meta=false cleanup=false "
            f"max_size={int(max_size)} max_fps={int(fps)} video_bit_rate={int(kbps) * 1000} video_codec_options={iv}")
    if len(args) > SCRCPY_ARGS_MAX: args = args.replace(" log_level=warn", "", 1)     # vẫn dài → bỏ mức nhật ký (mặc định info)
    return f"CLASSPATH={jar} " + args


def scrcpy_audio_cmd(jar, scid, bitrate=64000, short=False):
    """05/12c · H: lệnh scrcpy-server 2.4 chỉ bắt tiếng Opus (video=false audio=true control=false).
       short=True (điện thoại thật): phần đối số sau CLASSPATH=… luôn ≤ SCRCPY_ARGS_MAX byte."""
    br = max(16000, min(256000, int(bitrate or 64000)))
    if short:
        args = (f"app_process / com.genymobile.scrcpy.Server 2.4 scid={int(scid) & 0xFFFFFFFF:08x} log_level=warn "
                "video=false audio=true control=false tunnel_forward=true send_device_meta=false send_dummy_byte=true "
                f"cleanup=false audio_codec=opus audio_bit_rate={br} audio_source=output")
        if len(args) > SCRCPY_ARGS_MAX:
            args = args.replace(" log_level=warn", "", 1)
        return f"CLASSPATH={jar} " + args
    return (f"CLASSPATH={jar} app_process / com.genymobile.scrcpy.Server 2.4 scid={int(scid) & 0xFFFFFFFF:08x} log_level=warn "
            "video=false audio=true control=false tunnel_forward=true send_device_meta=false send_dummy_byte=true "
            f"send_codec_meta=true send_frame_meta=true cleanup=false audio_codec=opus audio_bit_rate={br} audio_source=output")


def android_major(val, serial=None):
    """05/12c · H: số bản Android lớn (VD '12L' → 12, '9' → 9, '8.0' → 8). Không rõ + có serial → hỏi ro.build.version.sdk."""
    m = re.match(r"^\s*(\d{1,2})", str(val or ""))
    if m:
        return int(m.group(1))
    if serial:
        code, out, _ = adb(serial, "shell", "getprop ro.build.version.sdk", timeout=6)
        ln = (out or "").strip().splitlines()[-1:] or [""]
        if code == 0 and ln[0].strip().isdigit():
            sdk = int(ln[0].strip())
            if sdk >= 35: return 15
            if sdk == 34: return 14
            if sdk == 33: return 13
            if sdk in (31, 32): return 12
            if sdk == 30: return 11
            if sdk == 29: return 10
            if sdk == 28: return 9
            if sdk in (26, 27): return 8
            return 7 if sdk > 0 else 0
    return 0


def sec_wrap(root, cmd):
    """Lệnh adb shell chạy cmd bằng uid 1000 (system): root → cpsu-su 1000. cmd không được có dấu nháy."""
    inner = f'{SU_DEV} 1000 -c "{cmd}"'
    return inner if root == "" else f"{root} '{inner}'"


def sec_root_kill(serial, root, pat):
    """Dọn tiến trình chạy bằng uid 1000 (shell không giết được) — giết bằng chính uid 1000 (qua su / daemon cpsu). Chạy nền, không chờ."""
    threading.Thread(target=adb, args=(serial, "shell", sec_wrap(root, f"pkill -f {pat}")), kwargs={"timeout": 8}, daemon=True).start()


def _sec_mark(serial, what):
    _SEC_ST[serial] = (time.time(), what)


def _sec_uid1000(serial, root):
    """Chạy được lệnh bằng uid 1000 theo cách root này không → (được?, mã thoát adb)."""
    code, out, _ = adb(serial, "shell", f"chmod 755 {SU_DEV} 2>/dev/null; " + sec_wrap(root, "id -u"), timeout=8)
    return out.strip().splitlines()[-1:] == ["1000"], code


def sec_daemon_up(serial):
    """04/12b · Máy không có su cho adb (MuMu 15 / KernelSU): "adb root" 1 lần → bật daemon cpsu (/data/adb/cpsu — cùng daemon "Root theo app"
       của phonectl; không cài su cho app, danh sách app được root giữ nguyên) ngoài nhóm tiến trình của adbd → "adb unroot". Daemon sống tới
       khi máy khởi động lại; cpsu luôn cho uid shell → lệnh thường chạy được uid 1000. adb root làm adbd của RIÊNG máy này khởi động lại
       2 lần (~3 giây). Trả (được?, lý do)."""
    if not SEC_ADBROOT: return False, "STREAM_SECURE_ADBROOT=0"
    t0, ok0 = _SEC_DMN.get(serial, (0.0, False))                          # lần trước được (máy vừa khởi động lại → daemon mất) → 1 phút sau được thử lại
    if time.time() - t0 < (60 if ok0 else SEC_DAEMON_S): return False, "vừa thử adb root"
    _SEC_DMN[serial] = (time.time(), False)
    code, out, err = adb(serial, "root", timeout=20)
    o = " ".join((out + " " + err).split())
    if "as root" not in o.lower() or "cannot" in o.lower(): return False, "adb root bị từ chối: " + o[:80]
    try:
        time.sleep(2.0)
        if not adb_ready(serial, 20): return False, "adb không nối lại sau adb root"
        code, out, _ = adb(serial, "shell", "id -u", timeout=8)
        if out.strip() != "0": return False, "adb root không thành root: " + out.strip()[:40]
        _push_pinned(serial, os.path.join(RTC, CPSU_FILE[0]), CPSU_TMP, "cpsu")
        sc = (f"D={CPSU_DIR_DEV}; mkdir -p $D; chmod 700 $D; "
              f"[ -x $D/cpsu ] || {{ cp {CPSU_TMP} $D/cpsu.new && chmod 755 $D/cpsu.new && mv -f $D/cpsu.new $D/cpsu; }}; "
              "for f in /sys/fs/cgroup/cgroup.procs /dev/cpuctl/cgroup.procs /acct/cgroup.procs; do { echo $$ > $f; } 2>/dev/null; done; "
              "$D/cpsu status --dir $D | grep -q RUNNING || $D/cpsu daemon --dir $D; sleep 1; $D/cpsu status --dir $D")
        code, out, err = adb(serial, "shell", sc, timeout=30)
        if "RUNNING" not in out: return False, "daemon cpsu không chạy: " + " ".join((out + " " + err).split())[-80:]
        _SEC_DMN[serial] = (time.time(), True)
        return True, " ".join(out.split())[-60:]
    except Exception as e:
        return False, f"lỗi {type(e).__name__}: {str(e)[:80]}"
    finally:
        adb(serial, "unroot", timeout=20)
        time.sleep(2.0)
        adb_ready(serial, 20)


def sec_plan(serial, probe=True):
    """Máy này lấy hình bằng màn ảo BẢO MẬT được không → cách chạy root (chuỗi: "su -c" · "su 0 sh -c" · "" = lệnh thường qua daemon cpsu /
       adb đã root) · None = dùng cách cũ. probe=False (bật lại nhanh giữa phiên): chỉ dùng kết quả đã hỏi, không gọi adb."""
    if not SEC_ON or SELFTEST: return None
    if _SEC_BAD.get(serial, 0) > time.time(): _sec_mark(serial, "bad"); return None
    st = _SEC.get(serial)
    if not probe: return st["root"] if st else None                    # bật lại nhanh giữa phiên: giữ đúng cách đang chạy (không hết hạn giữa phiên)
    if st and time.time() - st["t"] < SEC_RECHECK_S:
        if st["root"] is None: return None
        if _sec_uid1000(serial, st["root"])[0]: return st["root"]      # 04/12b: máy có thể vừa khởi động lại (daemon cpsu mất) → hỏi 1 lệnh
        _SEC.pop(serial, None)
    with _SEC_LOCK: lk = _SEC_LOCKS.setdefault(serial, threading.Lock())
    with lk:
        st = _SEC.get(serial)
        if st and time.time() - st["t"] < SEC_RECHECK_S: return st["root"]
        st = {"t": time.time(), "root": None, "why": ""}; _SEC[serial] = st
        code, out, _ = adb(serial, "shell", "getprop ro.build.version.sdk", timeout=8)
        ln = out.strip().splitlines()[-1:] or [""]
        sdk = int(ln[0].strip()) if code == 0 and ln[0].strip().isdigit() else 0
        if sdk and sdk < 30: st["why"] = f"Android SDK {sdk} (đã có màn ảo bảo mật)"; _SEC_ST.pop(serial, None); return None
        if not sdk: st["t"] = time.time() - SEC_RECHECK_S + 60; return None          # adb chưa trả lời → 1 phút sau hỏi lại
        if not ensure_sec_files(wait=False):                                          # đang tải ở luồng nền → 1 phút sau
            st["t"] = time.time() - SEC_RECHECK_S + 60; _sec_mark(serial, "dl"); return None
        try:
            _push_pinned(serial, os.path.join(RTC, SEC_FILE[0]), SEC_DEV, "scrcpy-cbsec")
            _push_pinned(serial, os.path.join(RTC, SU_FILE[0]), SU_DEV, "cpsu-su")
        except Exception as e:
            st["why"] = f"chép file lỗi {e}"[:120]; st["t"] = time.time() - SEC_RECHECK_S + 300; _sec_mark(serial, "push"); return None
        root = None; how = ""
        for m in SEC_ROOTS:                                               # su của giả lập (MuMu 12) · su AOSP · lệnh thường (daemon cpsu đang chạy / adb root)
            ok, code = _sec_uid1000(serial, m)
            if ok: root = m; break
            if code == -1 and m: break                                   # su treo (VD đang chờ bấm cho phép) → thôi su, khách không phải chờ thêm
        if root is None:                                                  # 04/12b: không su cho adb (MuMu 15 / KernelSU) → adb root bật daemon cpsu
            ok, how = sec_daemon_up(serial)
            if ok and _sec_uid1000(serial, "")[0]: root = ""
        if root is None:
            st["why"] = "không chạy được uid 1000 (su / daemon cpsu)" + (f" — {how}" if how else "")
            _sec_mark(serial, "noroot")
            _sec_say(serial, "noroot", f"  [hình {serial}] Android SDK {sdk}: {st['why']} → app chặn chụp màn vẫn hiện đen")
            return None
        st["root"] = root; _sec_mark(serial, "plan")
        _sec_say(serial, "plan", f"  [hình {serial}] Android SDK {sdk} · uid 1000 qua \"{root or 'daemon cpsu / adb root'}\""
                 + (f" (vừa bật daemon cpsu bằng adb root: {how})" if how else "") + " → lấy hình bằng màn ảo BẢO MẬT")
        return root


def sec_bad(serial, why):
    """Cách mới lỗi ở máy này → cách cũ SEC_BAD_S."""
    _SEC_BAD[serial] = time.time() + SEC_BAD_S; _SEC.pop(serial, None); _sec_mark(serial, "bad")
    _sec_say(serial, "bad", f"  [hình {serial}] màn ảo bảo mật: {why} → máy này dùng cách cũ {SEC_BAD_S // 60} phút")


def sec_summary(now=None):
    """04/12b · Tóm tắt màn ảo bảo mật của các máy lấy hình bằng scrcpy trong 6 giờ qua (phiên dài chỉ báo CBSEC 1 lần) → web (cloud_nodes.stream.sec): {"on": số máy đang
       chạy màn ảo bảo mật (scrcpy báo CBSEC on), "old": số máy còn cách cũ, "w": {lý do: số máy}} · chưa có máy nào → None."""
    now = now or time.time()
    on = 0; w = {}
    for serial, (t, what) in list(_SEC_ST.items()):
        if now - t > 6 * 3600: continue
        if what == "on": on += 1
        else: w[what] = w.get(what, 0) + 1
    if not on and not w: return None
    return {"on": on, "old": sum(w.values()), "w": dict(sorted(w.items()))}


def _recv_exact(s, n):
    b = bytearray()
    while len(b) < n:
        x = s.recv(n - len(b))
        if not x: raise EOFError
        b += x
    return bytes(b)


class _Bits:
    def __init__(self, b): self.b, self.i = b, 0
    def u(self, n):
        v = 0
        for _ in range(n):
            v = (v << 1) | ((self.b[self.i >> 3] >> (7 - (self.i & 7))) & 1); self.i += 1
        return v
    def ue(self):
        z = 0
        while self.u(1) == 0:
            z += 1
            if z > 31: raise ValueError("ue")
        return (1 << z) - 1 + (self.u(z) if z else 0)
    def se(self):
        k = self.ue(); return (k + 1) // 2 if k & 1 else -(k // 2)


def _sps_dims(cfg):
    """(rộng, cao) của hình đọc từ SPS H.264 trong gói cấu hình Annex-B. Không đọc được → None."""
    try:
        sps = next((n.rstrip(b"\x00") for n in re.split(b"\x00\x00\x01", cfg) if n and (n[0] & 0x1F) == 7), None)
        if not sps: return None
        rb = bytearray(); z = 0
        for x in sps[1:]:                                    # bỏ byte chống giả mã bắt đầu (00 00 03)
            if z >= 2 and x == 3: z = 0; continue
            rb.append(x); z = z + 1 if x == 0 else 0
        r = _Bits(bytes(rb)); prof = r.u(8); r.u(16); r.ue(); cf = 1
        if prof in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
            cf = r.ue()
            if cf == 3: r.u(1)
            r.ue(); r.ue(); r.u(1)
            if r.u(1):
                for k in range(8 if cf != 3 else 12):
                    if r.u(1):
                        last = nxt = 8
                        for _ in range(16 if k < 6 else 64):
                            if nxt: nxt = (last + r.se() + 256) % 256
                            last = nxt or last
        r.ue(); t = r.ue()
        if t == 0: r.ue()
        elif t == 1:
            r.u(1); r.se(); r.se()
            for _ in range(r.ue()): r.se()
        r.ue(); r.u(1)
        wm, hm = r.ue() + 1, r.ue() + 1; fmo = r.u(1)
        if not fmo: r.u(1)
        r.u(1)
        w, h = wm * 16, (2 - fmo) * hm * 16
        if r.u(1):
            cl, cr, ct, cb = r.ue(), r.ue(), r.ue(), r.ue()
            cx = 1 if cf in (0, 3) else 2; cy = (2 if cf == 1 else 1) * (2 - fmo)
            w -= (cl + cr) * cx; h -= (ct + cb) * cy
        return (w, h) if w > 0 and h > 0 else None
    except Exception:
        return None



class _BitW:
    """Ghi từng bit (ngược với _Bits) — dùng viết lại SPS."""
    def __init__(self): self.b = bytearray(); self.n = 0
    def bit(self, x):
        if self.n == 0: self.b.append(0)
        if x: self.b[-1] |= 0x80 >> self.n
        self.n = (self.n + 1) & 7
    def u(self, n, v):
        for k in range(n - 1, -1, -1): self.bit((v >> k) & 1)
    def ue(self, v):
        v += 1; self.u(v.bit_length() - 1, 0); self.u(v.bit_length(), v)


def _rbsp(x):
    """Bỏ byte chống giả mã bắt đầu (00 00 03 → 00 00)."""
    rb = bytearray(); z = 0
    for c in x:
        if z >= 2 and c == 3: z = 0; continue
        rb.append(c); z = z + 1 if c == 0 else 0
    return bytes(rb)


def _ebsp(rb):
    """Thêm byte chống giả mã (00 00 0x với x ≤ 3 → 00 00 03 0x)."""
    out = bytearray(); z = 0
    for c in rb:
        if z >= 2 and c <= 3: out.append(3); z = 0
        out.append(c); z = z + 1 if c == 0 else 0
    return bytes(out)


def _sps_vui_scan(rb):
    """Đọc SPS (RBSP, không có byte đầu NAL) tới hết VUI → dict: refs (max_num_ref_frames) · poc (pic_order_cnt_type) ·
       pos_vui / pos_br (vị trí bit cờ vui_parameters_present / bitstream_restriction; pos_br None = không có VUI) ·
       br (None | 7 số của bitstream_restriction) · end (vị trí bit ngay sau VUI)."""
    r = _Bits(rb); prof = r.u(8); r.u(16); r.ue(); cf = 1
    if prof in (100, 110, 122, 244, 44, 83, 86, 118, 128, 138, 139, 134, 135):
        cf = r.ue()
        if cf == 3: r.u(1)
        r.ue(); r.ue(); r.u(1)
        if r.u(1):
            for k in range(8 if cf != 3 else 12):
                if r.u(1):
                    last = nxt = 8
                    for _ in range(16 if k < 6 else 64):
                        if nxt: nxt = (last + r.se() + 256) % 256
                        last = nxt or last
    r.ue(); poc = r.ue()
    if poc == 0: r.ue()
    elif poc == 1:
        r.u(1); r.se(); r.se()
        for _ in range(r.ue()): r.se()
    refs = r.ue(); r.u(1); r.ue(); r.ue()
    if not r.u(1): r.u(1)
    r.u(1)
    if r.u(1): r.ue(); r.ue(); r.ue(); r.ue()
    d = {"refs": refs, "poc": poc, "pos_vui": r.i, "pos_br": None, "br": None}
    if r.u(1):
        if r.u(1) and r.u(8) == 255: r.u(32)
        if r.u(1): r.u(1)
        if r.u(1):
            r.u(4)
            if r.u(1): r.u(24)
        if r.u(1): r.ue(); r.ue()
        if r.u(1): r.u(32); r.u(32); r.u(1)
        hrd = 0
        for _ in range(2):                                    # nal_hrd · vcl_hrd
            if r.u(1):
                hrd = 1; n = r.ue() + 1; r.u(8)
                for _ in range(n): r.ue(); r.ue(); r.u(1)
                r.u(20)
        if hrd: r.u(1)
        r.u(1)
        d["pos_br"] = r.i
        if r.u(1): d["br"] = (r.u(1), r.ue(), r.ue(), r.ue(), r.ue(), r.ue(), r.ue())
    d["end"] = r.i
    return d


def _rbsp_tail_ok(rb, i):
    """Sau bit i chỉ còn rbsp_stop_one_bit (1) + các bit 0."""
    r = _Bits(rb); r.i = i; total = len(rb) * 8
    if i >= total or r.u(1) != 1: return False
    while r.i < total:
        if r.u(1): return False
    return True


def _sps_low_delay(nal):
    """06/12g: SPS (NAL 7, có byte đầu NAL) → (SPS mới | None, ghi chú). SPS mới khai VUI bitstream_restriction:
       max_num_reorder_frames = 0, max_dec_frame_buffering = max_num_ref_frames (libwebrtc tự ghi thế ở phía gửi, cbrtc thì không).
       Thiếu khai này, bộ giải mã phần cứng Android trong WebRTC (không bật chế độ ít trễ như đường TCP của app) giữ vài khung rồi mới
       xuất → hình UDP trễ thêm, màn ít đổi thì như đứng (app tưởng đứng hình UDP, về TCP).
       Giữ nguyên (None) khi: đã khai đúng · có thể có khung B (poc ≠ 2 và > 1 khung tham chiếu) · đọc / kiểm lại không khớp."""
    try:
        if len(nal) < 4 or len(nal) > 512 or (nal[0] & 0x1F) != 7: return None, "không phải SPS"
        rb = _rbsp(nal[1:]); d = _sps_vui_scan(rb)
        if not _rbsp_tail_ok(rb, d["end"]): return None, "đuôi SPS lạ — giữ nguyên"
        refs, br = d["refs"], d["br"]
        desc = f"hồ sơ {nal[1]} · poc {d['poc']} · {refs} khung tham chiếu"
        if d["poc"] != 2 and refs > 1: return None, desc + " · có thể có khung B — giữ nguyên"
        if br and br[5] == 0 and br[6] <= max(1, refs): return None, desc + " · đã khai không xếp lại khung"
        src = _Bits(rb); w = _BitW()
        pos = d["pos_vui"] if d["pos_br"] is None else d["pos_br"]
        for _ in range(pos): w.bit(src.u(1))
        if d["pos_br"] is None: w.u(9, 0x100)                   # có VUI + 8 cờ 0 (tỉ lệ điểm ảnh, quét, màu, vị trí sắc độ, nhịp, 2 HRD, pic_struct)
        mvo, bpp, bpm, mvh, mvv = br[:5] if br else (1, 2, 1, 16, 16)
        w.bit(1); w.bit(mvo); w.ue(bpp); w.ue(bpm); w.ue(mvh); w.ue(mvv); w.ue(0); w.ue(max(1, refs))
        end = len(w.b) * 8 - (8 - w.n) % 8
        w.bit(1)                                               # rbsp_stop_one_bit, phần còn lại của byte = 0
        nb = bytes(w.b); d2 = _sps_vui_scan(nb)
        if (d2["refs"] != refs or d2["poc"] != d["poc"] or d2["end"] != end or not d2["br"] or d2["br"][5] != 0
                or not _rbsp_tail_ok(nb, d2["end"]) or nb[:3] != rb[:3]): return None, desc + " · kiểm lại không khớp — giữ nguyên"
        out = nal[:1] + _ebsp(nb)
        if _sps_dims(b"\x00\x00\x00\x01" + out) != _sps_dims(b"\x00\x00\x00\x01" + nal): return None, desc + " · cỡ hình lệch — giữ nguyên"
        return out, desc + (" · thiếu VUI" if d["pos_br"] is None else " · VUI chưa khai xếp khung") + " → đã khai không xếp lại khung"
    except Exception as e:
        return None, f"không đọc được SPS ({type(e).__name__}) — giữ nguyên"


_VUI_CACHE = {}


def _au_low_delay(data):
    """06/12g: khung Annex-B → (khung với SPS đã qua _sps_low_delay, ghi chú SPS đầu tiên | ""). Chỉ xét các NAL trước lát hình đầu tiên;
       nhớ theo SPS gốc (SPS lặp lại ở mỗi khung khoá)."""
    p = data.find(b"\x00\x00\x01")
    if p < 0 or p > 8: return data, ""
    reps = []; note = ""; i = p
    while i >= 0:
        s = i + 3
        if s >= len(data): break
        t = data[s] & 0x1F
        if t in (1, 5): break                                   # tới lát hình → hết phần đầu khung
        j = data.find(b"\x00\x00\x01", s)
        if t == 7:
            nal = data[s:len(data) if j < 0 else j].rstrip(b"\x00")
            r = _VUI_CACHE.get(nal)
            if r is None:
                if len(_VUI_CACHE) > 32: _VUI_CACHE.clear()
                r = _VUI_CACHE[nal] = _sps_low_delay(nal)
            if r[0] is not None: reps.append((s, s + len(nal), r[0]))
            note = note or r[1]
        i = j
    if not reps: return data, note
    parts = []; k = 0
    for a, b, new in reps: parts += [data[k:a], new]; k = b
    parts.append(data[k:])
    return b"".join(parts), note


class ScrcpySource:
    """Nguồn hình "ảo" khi lấy hình thẳng từ Android: không quay cửa sổ, chỉ giữ kích thước màn hình máy (wm size → độ phân giải đã mua)."""
    def __init__(self, serial, res=None):
        self.serial = serial; self.res = res; self.cw = self.ch = 0; self.closed = False; self.stopping = False

    def open(self):
        adb_connect(self.serial)
        sz = device_size(self.serial)
        if not sz:
            time.sleep(1); adb_connect(self.serial); sz = device_size(self.serial)
        if not sz:
            m = re.match(r"^\s*(\d{3,4})\s*x\s*(\d{3,4})\s*$", str(self.res or ""))
            sz = (int(m.group(1)), int(m.group(2))) if m else None
        self.cw, self.ch = sz or (720, 1280)
        return self.cw, self.ch

    def resized(self): return False
    def stop(self): self.stopping = True


# ---------- 16/11k: HÌNH VỠ / NHIỄU MÀU khi đổi FPS ----------
# Khách đổi FPS (máy chạy 60–120 khung) mà xem bằng iPhone (xin 30) → bộ nén trong máy ảo bỏ qua giới hạn khung → máy chủ tưởng mạng
# yếu, hạ bậc độ phân giải → scrcpy ra cỡ 360x640 / 536x960 … (cạnh KHÔNG chia hết 16). Bộ nén trong máy ảo + bộ giải mã iPhone
# (VideoToolbox) dễ ra hình nhiễu màu / sọc ngang với cỡ lẻ như vậy. Giờ: (1) max_size cho scrcpy chọn sao cho CẢ HAI cạnh chia hết 16
# (lệch tỉ lệ < 2%) · (2) bộ nén chia 1 khung thành nhiều gói (nhiều lát) → ghép lại đủ khung rồi mới gửi (trước: gửi từng lát như 1
# khung → app giải mã khung thiếu → sọc / nhiễu; còn bị đếm gấp đôi khung → tưởng Android gửi thừa khung → hạ độ phân giải oan)
# · (3) bộ scrcpy cũ được dọn hẳn trong máy khi bật bộ mới. Tắt (1): STREAM_ALIGN16=0 · tắt (2): STREAM_SLICE_JOIN=0.
SCR_ALIGN = 8 if str(C.get("STREAM_ALIGN16", "1")).strip() == "0" else 16
SLICE_JOIN = str(C.get("STREAM_SLICE_JOIN", "1")).strip() != "0"
SLICE_WAIT = 0.03                         # giây chờ lát tiếp theo của khung đang ghép (chỉ khi chưa biết khung có mấy lát)
SLICE_WAIT_MAX = 0.25                     # đã TIN cách chia lát mà khung còn thiếu lát → chờ lát kế tối đa chừng này giây (17/11e: 0,12 rồi gửi khung
                                          # thiếu; 17/11f: 0,25 rồi BỎ khung — máy ảo khựng dưới 0,25 giây giữa khung không còn làm vỡ / đứng hình)
_SLICE_SAID = set()
# 17/11f — HÌNH VẪN VỠ trên nhiều máy (admin báo 23:01 17/11). Bản 16/11k / 17/11e còn 3 lỗ:
#   (a) cách chia lát chỉ nhớ trong 1 lần chạy bộ nén → mỗi lần bộ nén bật lại (đổi chất lượng, mạng yếu, xoay máy…) KHUNG ĐẦU bị gửi
#       thiếu lát → hình vỡ tới khung khoá kế;
#   (b) "cách chia lát" học từ BẤT KỲ khung nào, kể cả khung bị gửi thiếu do hết giờ chờ → học sai 1 lần là MỌI khung sau bị cắt cụt
#       (hình vỡ mãi, không tự hết);
#   (c) hết giờ chờ mà khung còn thiếu lát vẫn gửi → app giải mã khung thiếu → nhiễu màu.
# Giờ: chỉ học cách chia lát từ khung CHẮC CHẮN đủ (gói đầu của khung kế đã tới), lặp lại SLICE_CONFIRM khung liền mới tin; nhớ theo
# (máy, cỡ hình) qua các lần bật lại bộ nén; hết giờ chờ mà thiếu lát cuối theo cách chia đã tin → KHÔNG gửi (báo phiên xem chờ khung khoá
# kế — đứng hình ≤ ~1 giây thay vì hình vỡ); bộ nén chia lát không cố định (số lát đổi theo nội dung) → nhận ra và thôi gửi sớm theo cách
# chia; khung ĐẦU của mỗi lần bật bộ nén được giữ lại 1 nhịp xem có lát kế không.
SLICE_WAIT_NEW = 0.06                     # chưa biết cách chia lát: chờ lát kế tối đa chừng này giây rồi mới coi khung là đủ
SLICE_CONFIRM = 3                         # cách chia lát lặp lại ngần này khung liền mới tin (gửi sớm khi đủ lát)
SLICE_CONFIRM_VAR = 30                    # bộ nén từng đổi cách chia giữa chừng → phải lặp lại ngần này khung liền mới tin lại
SLICE_CUT_RUN = 3                         # ngần này khung liền bị coi là "thiếu lát" → cách chia đã đổi → học lại (không đứng hình mãi)
_SLICE_MEM = {}                           # (máy, rộng, cao) → {"multi", "layout", "var", "t"}: nhớ qua các lần bật lại bộ nén + lần bật lại phát hình
_SLICE_CUT_SAID = {}
_SLICE_F = os.path.join(B, "redroid", "slice_mem.json")
_SLICE_DIRTY = [False]
def _slice_mem_get(serial, w, h):
    m = _SLICE_MEM.get((serial, int(w or 0), int(h or 0)))
    return m if m and time.time() - m.get("t", 0) < 6 * 3600 else None
def _slice_mem_put(serial, w, h, multi, layout, var=False):
    if not serial or not w or not h: return
    if len(_SLICE_MEM) > 4000: _SLICE_MEM.clear()
    _SLICE_MEM[(serial, int(w), int(h))] = {"multi": bool(multi), "layout": tuple(layout) if layout else None, "var": bool(var), "t": time.time()}
    _SLICE_DIRTY[0] = True
def _slice_mem_save():
    """Ghi cái đã nhớ ra redroid/slice_mem.json (phát hình bật lại không phải học lại → không có khung vỡ đầu tiên). Gọi 30 giây / lần."""
    if not _SLICE_DIRTY[0] or SELFTEST: return
    _SLICE_DIRTY[0] = False
    try:
        now = time.time()
        d = {f"{k[0]}|{k[1]}|{k[2]}": {"multi": v["multi"], "layout": list(v["layout"]) if v.get("layout") else None, "var": bool(v.get("var")), "t": v["t"]}
             for k, v in list(_SLICE_MEM.items()) if now - v.get("t", 0) < 6 * 3600}
        os.makedirs(os.path.dirname(_SLICE_F), exist_ok=True)
        with open(_SLICE_F + ".tmp", "w", encoding="utf-8") as f: json.dump(d, f)
        os.replace(_SLICE_F + ".tmp", _SLICE_F)
    except (OSError, TypeError, ValueError): pass
def _slice_mem_load():
    try:
        with open(_SLICE_F, encoding="utf-8") as f: d = json.load(f)
        now = time.time()
        for k, v in d.items():
            ser, w, h = k.rsplit("|", 2)
            if now - float(v.get("t") or 0) < 6 * 3600:
                _SLICE_MEM[(ser, int(w), int(h))] = {"multi": bool(v.get("multi")), "layout": tuple(int(x) for x in v["layout"]) if v.get("layout") else None,
                                                     "var": bool(v.get("var")), "t": float(v["t"])}
    except Exception: pass
_slice_mem_load()


def _scr_out(nw, nh, m):
    """Cỡ hình scrcpy 2.4 sẽ phát cho màn nw×nh với max_size m (y như ScreenInfo.computeVideoSize của scrcpy)."""
    w, h = int(nw) & ~7, int(nh) & ~7
    if m > 0:
        portrait = h > w
        major, minor = (h, w) if portrait else (w, h)
        if major > m:
            minor = (minor * int(m) // major + 4) & ~7
            major = int(m)
        w, h = (minor, major) if portrait else (major, minor)
    return w, h


def _scr_max(nw, nh, want):
    """max_size cho scrcpy: LỚN NHẤT ≤ want mà hình ra có CẢ HAI cạnh chia hết 16 (không có thì trả want như cũ)."""
    try: nw, nh, want = int(nw), int(nh), int(want)
    except (TypeError, ValueError): return want
    if SCR_ALIGN <= 8 or nw <= 0 or nh <= 0: return want
    major = max(nw, nh) & ~7
    top = major if want <= 0 or want >= major else want
    if top >= major:
        w, h = _scr_out(nw, nh, 0)
        if w % 16 == 0 and h % 16 == 0: return want
        top = major - 1
    m = top & ~15
    while m >= max(160, int(top * 0.8)):
        w, h = _scr_out(nw, nh, m)
        if w % 16 == 0 and h % 16 == 0 and abs(w / h - nw / nh) <= 0.02 * (nw / nh): return m
        m -= 16
    return want


def _first_mb(au):
    """first_mb_in_slice của lát hình ĐẦU TIÊN trong gói Annex-B: 0 = đầu khung · > 0 = lát tiếp theo của khung trước · None = không có lát."""
    try:
        i = 0; n = len(au)
        while True:
            j = au.find(b"\x00\x00\x01", i)
            if j < 0 or j + 4 >= n: return None
            if au[j + 3] & 0x1F in (1, 5):
                raw = au[j + 4:j + 16]; rb = bytearray(); z = 0
                for x in raw:                                    # bỏ byte chống giả mã (00 00 03)
                    if z >= 2 and x == 3: z = 0; continue
                    rb.append(x); z = z + 1 if x == 0 else 0
                return _Bits(bytes(rb)).ue()
            i = j + 3
    except Exception:
        return None


_CBV_STAT_RE = re.compile(r"cbvideo stats:\s*([\d.]+)s in (\d+) sub (\d+) rep (\d+) out (\d+) \(([\d.]+) fps\) read ([\d.]+) ms conv ([\d.]+) ms"
                          r"(?: enc ([\d.]+) ms (\w+))?")


def _cbv_stat(t):
    """27/11f-g: 'cbvideo stats: 5.0s in 90 sub 80 rep 1 out 81 (16.2 fps) read 9.1 ms conv 6.3 ms' → dict cho Thông số web (None = không đọc được).
       in = khung màn ảo đưa tới · sub = khung đã nạp bộ nén · out = khung bộ nén ra · read / conv = thời gian đọc hình / đổi màu mỗi khung."""
    m = _CBV_STAT_RE.search(t or "")
    if not m: return None
    sec = max(0.1, float(m.group(1)))
    d = {"in": round(int(m.group(2)) / sec, 1), "sub": round(int(m.group(3)) / sec, 1), "out": float(m.group(6)),
         "read": float(m.group(7)), "conv": float(m.group(8))}
    if m.group(9): d["enc"] = float(m.group(9)); d["by"] = m.group(10)          # 27/11h: thời gian nén mỗi khung + bộ nén (oh264)
    return d


def cmd_jar_ok(serial):
    """22/12d (như máy thật 21/12r10): máy này chắc chắn sẽ chạy bản cbsec (hiểu lệnh K) — file đã có ở máy chủ, chưa bị gạt. Không gọi adb."""
    if not STREAM_CMD or not serial or _CMD_BAD.get(serial, 0) > time.time(): return False
    if _CMD_JAR.get(serial) == SEC_FILE[1]: return True
    try: return bool(ensure_cmd_file(wait=False))
    except Exception: return False


def cmd_jar(serial, push=True):
    """06/12g: máy này lấy hình bằng scrcpy-server-cbsec (có lệnh K / B) thay bản gốc? push=False (bật lại nhanh): chỉ theo lần chép trước."""
    if not STREAM_CMD or _CMD_BAD.get(serial, 0) > time.time(): return False
    if _CMD_JAR.get(serial) == SEC_FILE[1]: return True
    if not push or not ensure_cmd_file(wait=False): return False         # chỉ cần file jar (không cần STREAM_SECURE / cpsu)
    try:
        _push_pinned(serial, os.path.join(RTC, SEC_FILE[0]), SEC_DEV, "scrcpy-cbsec")
    except AdbGone:
        raise
    except Exception as e:
        log(f"  [hình {serial}] chép scrcpy-cbsec lỗi ({str(e)[:120]}) → scrcpy gốc"); return False
    _CMD_JAR[serial] = SEC_FILE[1]
    return True


CMD_STRIKE_S = 1800                                # 06/12h: bộ nén cbsec phải dừng bất thường 2 lần trong 30 phút mới bị gạt về scrcpy gốc
_CMD_STRIKE = {}                                   # 06/12h · serial → [số lần, lúc lần đầu]
def cmd_strike(serial, why):
    """06/12h: 1 lần dừng bất thường chưa đủ kết luận (S10 06/12 18:23: phiên bị đá đúng lúc vừa gửi lệnh → bị gạt oan 6 giờ, mất đổi bitrate
       tại chỗ → 4G/5G lag). Lần 1: chỉ ghi nhớ + bật lại bằng bản cbsec · lần 2 trong CMD_STRIKE_S: gạt như cũ. True = đã gạt."""
    now = time.time(); n, t0 = _CMD_STRIKE.get(serial) or (0, now)
    if now - t0 > CMD_STRIKE_S: n, t0 = 0, now
    n += 1; _CMD_STRIKE[serial] = (n, t0)
    if n >= 2:
        _CMD_STRIKE.pop(serial, None); cmd_mark_bad(serial, f"{why} (lần {n} trong {CMD_STRIKE_S // 60} phút)"); return True
    log(f"  [hình {serial}] scrcpy-cbsec {why} — lần 1, bật lại vẫn bằng bản cbsec (lần 2 trong {CMD_STRIKE_S // 60} phút mới về scrcpy gốc)")
    return False


_CBV_NOB = {}                                      # 06/12i · serial → lúc hết "cbvideo máy này không nhận lệnh B" (vẫn K; đổi bitrate thì bật lại như cũ)
def cbv_b_strike(serial):
    """06/12i: cbvideo dừng ngay sau lệnh B / K: 2 lần trong CMD_STRIKE_S → máy này thôi gửi B CMD_BAD_S giây. True = đã thôi."""
    now = time.time(); k = "cbv:" + str(serial); n, t0 = _CMD_STRIKE.get(k) or (0, now)
    if now - t0 > CMD_STRIKE_S: n, t0 = 0, now
    n += 1; _CMD_STRIKE[k] = (n, t0)
    if n >= 2:
        _CMD_STRIKE.pop(k, None); _CBV_NOB[serial] = now + CMD_BAD_S
        log(f"  [cbvideo {serial}] dừng ngay sau lệnh đổi bitrate (lần {n} trong {CMD_STRIKE_S // 60} phút) → thôi gửi B {CMD_BAD_S // 3600} giờ"); return True
    log(f"  [cbvideo {serial}] dừng ngay sau lệnh — lần 1, bật lại (lần 2 trong {CMD_STRIKE_S // 60} phút mới thôi gửi B)")
    return False


def cmd_mark_bad(serial, why, secs=None):
    """06/12g: bản cbsec không ra hình / không bật được ở máy này → scrcpy gốc secs giây (mặc định CMD_BAD_S)."""
    secs = CMD_BAD_S if secs is None else int(secs)
    _CMD_BAD[serial] = time.time() + secs; _CMD_JAR.pop(serial, None)
    log(f"  [hình {serial}] scrcpy-cbsec (lệnh K / B) {why} → máy này dùng scrcpy gốc {max(1, secs // 60)} phút")


def over_get(serial, now=None):
    """22/12f (như máy thật 21/12r9): hệ số bù đã học của máy (kẹp OVER_LO0–1; chưa có / quá hạn → 1.0)."""
    now = time.time() if now is None else now
    m = _OVER_MEM.get(serial)
    return max(OVER_LO0, min(1.0, m[0])) if m and 0 <= now - m[1] < OVER_MEM_S else 1.0


def over_put(serial, v, now=None):
    if len(_OVER_MEM) > 2000: _OVER_MEM.clear()
    _OVER_MEM[serial] = (float(v), time.time() if now is None else now)


def over_next(over, kbps, m):
    """22/12f (như máy thật 21/12r9) · Hàm thuần: hệ số bù kế tiếp. m = kbps bộ nén ra THẬT khi đang ở hệ số over, kbps = mức phiên xin.
       Vượt > 15 % → hạ ngay đúng tỉ lệ (1 bước tối đa còn một nửa) · thiếu > 5 % → nhả từ từ · ở giữa → giữ nguyên (không dao động)."""
    if m > kbps * 1.15: return max(OVER_LO, over * max(0.5, kbps / m))
    if m < kbps * 0.95 and over < 1.0: return min(1.0, over * min(1.12 if m < kbps * 0.75 else 1.06, max(1.0, kbps / max(1.0, m))))
    return over


class ScrcpyVideo:
    """Hình lấy THẲNG từ Android: scrcpy-server 2.4 (video=true, control=false) mã hoá H.264 ngay trong máy → từng khung Annex-B → on_au.
       Dùng khi Windows không quay được cửa sổ giả lập (Windows 10 trước 1903: PrintWindow chỉ ra màn ĐEN với MEmu).
       Cùng giao diện với Encoder (start / stop / proc / enc / failed_early). Khung khoá mỗi ~1 giây; máy xoay → on_size(rộng, cao)."""
    def __init__(self, serial, max_size, fps, kbps, on_au, on_size=None, iframe=1.0, quick=False, ready_wait=12.0, kind="scrcpy", decl=0, ov=False):
        self.serial, self.max_size, self.fps, self.kbps, self.on_au, self.on_size = serial, int(max_size), int(fps), int(kbps), on_au, on_size
        self.ov = bool(ov) and kind != "cbv"                             # 22/12f: phiên 4G/5G → bù khi bộ nén phát vượt mức (xem OVER_ON)
        self.decl = max(0, int(decl or 0)) if kind != "cbv" else 0       # 05/12b: số khung/giây khai cho bộ nén (0 = scrcpy khai 60 như cũ)
        self.quick, self.ready_wait = bool(quick), float(ready_wait)   # quick: phiên này vừa chạy scrcpy tốt → bật lại khỏi hỏi adb / kiểm file (đỡ ~0,3 giây đứng hình)
        try: self.iframe = max(0.1, min(30.0, float(iframe)))           # 22/12d: tới 30 (trước kẹp 5 → lịch thưa 15 giây của đường UDP không có tác dụng)
        except (TypeError, ValueError): self.iframe = 1.0
        self.kind = "cbv" if kind == "cbv" else "scrcpy"                 # 27/11f: "cbv" = cbvideo.jar (Android 9) — cùng giao thức, khác chương trình trong máy
        self.oh264 = None                                                # 27/11h: cbvideo nén bằng openh264 (libcbenc.so) — None = chưa xét
        self.enc = "cbvideo" if self.kind == "cbv" else "scrcpy"; self.proc = None; self.sock = None; self.fport = None; self.stopped = False
        self.lock = threading.Lock(); self.w = self.h = 0; self.frames_in = 0; self.started = 0.0
        self.scid = 0; self.pk_in = 0; self.cont_in = 0; self.multi = False; self.layout = None   # 16/11k: gói / lát tiếp theo / khung nhiều lát
        self.cut_in = 0; self._lay_c = None; self._lay_n = 0; self._cut_run = 0                  # 17/11f: khung thiếu lát đã bỏ · cách chia đang kiểm
        self._prev = ""; self._mem_t = 0.0; self._var = False; self._cut_to = False              # khung trước: "emit" đã gửi · "cut" đã bỏ · chia lát không cố định
        self.sec = None                                                  # 04/12: cách chạy root khi lấy hình bằng màn ảo BẢO MẬT (uid 1000) · None = cách cũ
        self.cmdjar = False                                              # 06/12g: chạy bản cbsec (có lệnh K / B) dù không cần màn ảo bảo mật
        self.cmd_ok = False                                              # 06/12g: tiến trình này báo "CBCMD on" → hiểu lệnh K / B
        self._cmd_lk = threading.Lock()                                  # 22/12f: lệnh K / B gửi từ 2 luồng (phiên xem + luồng đọc khung) không xen byte
        self._over = over_get(serial) if OVER_ON and self.ov else 1.0    # 22/12f: hệ số bù bitrate (xem OVER_ON)
        self._dip_t = 0.0; self.kf_kb = 0; self.kf_dip = 0                # 22/12f: đang hạ mức chờ khung khoá (từ lúc) · cỡ khung khoá gần nhất (KB): tự có / có hạ mức
        self._ov_w = None; self._ov_skip = 0.0; self._ov_log = (0.0, 1.0); self._ov_kc = False   # [lúc đầu, byte, gói, gói to nhất] · bỏ số đo trước lúc này · nhật ký · đang ở lát của khung khoá
        self.t_cmd = 0.0                                                 # 06/12g: lúc gửi lệnh K / B gần nhất (bộ nén dừng ngay sau đó → máy này không chịu lệnh)

    def start(self):
        """Bật scrcpy-server + nối socket hình → (rộng, cao) THẬT của hình. Lỗi → RuntimeError."""
        self.started = time.time()
        if not self.quick:
            if self.ready_wait > 0 and not adb_ready(self.serial, self.ready_wait): raise AdbGone(f"adb không thấy máy {self.serial}")
            if self.kind == "cbv":
                if not ensure_cbv(): raise RuntimeError("thiếu cbvideo.jar")
                self.oh264 = ensure_cbv_lib()
                push_cbv(self.serial, lib=self.oh264)
            else:
                if not ensure_jar(): raise RuntimeError("thiếu scrcpy-server")
                push_jar(self.serial)
        if self.kind == "scrcpy": self.sec = sec_plan(self.serial, probe=not self.quick)    # 04/12: app chặn chụp màn không còn đen
        self.cmdjar = (self.kind == "scrcpy" and self.sec is None
                       and cmd_jar(self.serial, push=not self.quick))                      # 06/12g: lệnh K / B tại chỗ (máy ảo + điện thoại thật)
        if self.kind == "scrcpy" and self.sec is None and not self.cmdjar: self.iframe = min(self.iframe, 1.0)      # 22/12d: không có lệnh K → khung khoá dày như cũ
        try:
            return self._launch()
        except AdbGone:
            raise
        except Exception as e:
            if self.cmdjar and not self.stopped:                         # 06/12g: bản cbsec (lệnh K / B) không bật được → scrcpy gốc ngay, khách không thấy lỗi
                cmd_mark_bad(self.serial, f"không bật được ({str(e).strip()[:100] or type(e).__name__})", 1800)
                self.cmdjar = False; self.iframe = min(self.iframe, 1.0)      # 22/12d: không có lệnh K → khung khoá dày như cũ
                return self._launch()
            if self.sec is None or self.stopped: raise
            sec_bad(self.serial, f"không ra hình ({str(e).strip()[:120] or type(e).__name__})")
            self.sec = None; self._swept = False                        # chạy lại NGAY bằng cách cũ (khách không thấy lỗi)
            self.iframe = min(self.iframe, 1.0)                          # 22/12d: scrcpy gốc (không có lệnh K) → khung khoá dày như cũ
            return self._launch()

    def _launch(self):
        scid = random.randint(1, 0x7FFFFFFF); self.scid = scid
        if self.kind == "cbv":
            if self.oh264 is None: self.oh264 = ensure_cbv_lib()            # bật lại nhanh (quick): file đã có trong máy từ lần trước
            cmd = (f"CLASSPATH={CBV_DEV} app_process / com.cloudblue.A9Video scid={scid:08x} max_size={self.max_size} "
                   f"max_fps={self.fps} video_bit_rate={self.kbps * 1000} i_frame={self.iframe:g} stats={CBV_STATS}"
                   + (f" lib={CBV_LIB_DEV} enc_threads={CBV_THREADS}" if self.oh264 else ""))
        elif self.sec is None and scrcpy_short_args(self.serial):
            # 05/12: điện thoại THẬT Samsung (S10 Android 12 đo thật): app_process SẬP "stack corruption detected" trong
            # ACodec::reconfigEncoder4OtherApps khi tổng đối số ≥ ~260 byte (245 / 255 chạy, 265 sập; xấu nhất ở đây 254) → chỉ ghi tuỳ chọn KHÁC mặc định.
            if not self.cmdjar: self._over = 1.0                           # 22/12f: scrcpy gốc không đổi bitrate tại chỗ được → không bù
            cmd = scrcpy_short_cmd(SEC_DEV if self.cmdjar else JAR_DEV, scid, self.max_size, self.fps, self._kout(self.kbps), self.iframe, self.decl)
        else:
            if self.sec is None and not self.cmdjar: self._over = 1.0      # 22/12f: scrcpy gốc không đổi bitrate tại chỗ được → không bù
            cmd = (f"CLASSPATH={SEC_DEV if (self.sec is not None or self.cmdjar) else JAR_DEV} app_process / com.genymobile.scrcpy.Server 2.4 scid={scid:08x} log_level=warn "
                   "video=true audio=false control=false tunnel_forward=true send_device_meta=false send_dummy_byte=true "
                   "send_codec_meta=true send_frame_meta=true cleanup=false power_on=false video_codec=h264 "
                   f"max_size={self.max_size} max_fps={self.fps} video_bit_rate={self._kout(self.kbps) * 1000} video_codec_options="
                   + ("i-frame-interval=1" if abs(self.iframe - 1.0) < 1e-6 else f"i-frame-interval:float={self.iframe:g}")
                   + (f",frame-rate={self.decl}" if self.decl > 0 else ""))           # 05/12b: khai đúng số khung thật (bộ nén phần mềm chia bit theo số khung khai)
            if self.sec is not None: cmd = sec_wrap(self.sec, cmd)      # 04/12: uid 1000 → màn ảo bảo mật
        with self.lock:
            if self.stopped: raise RuntimeError("đã dừng")
            self.proc = subprocess.Popen([ADB, "-s", self.serial, "shell", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, creationflags=NOWIN)
        threading.Thread(target=self._srvlog, args=(self.proc,), daemon=True).start()
        code, out, err = adb(self.serial, "forward", "tcp:0", f"localabstract:scrcpy_{scid:08x}", timeout=10)
        with self.lock: self.fport = int(out.strip()) if out.strip().isdigit() else None
        if not self.fport:
            self._kill()
            raise (AdbGone if any(w in (err or out).lower() for w in _ADB_GONE) else RuntimeError)("forward: " + (err or out)[-200:])
        t0 = time.time(); sock = None
        while time.time() - t0 < 10 and not self.stopped:
            if self.proc.poll() is not None: break               # máy chủ scrcpy thoát ngay (VD máy không có bộ mã hoá) → xem nhật ký [scrcpy …]
            try:
                s = socket.create_connection(("127.0.0.1", self.fport), timeout=2); s.settimeout(3)
                if s.recv(1) == b"\x00": sock = s; break
                s.close()
            except OSError: pass
            time.sleep(0.15)
        if not sock: self._kill(); raise RuntimeError(("cbvideo" if self.kind == "cbv" else "scrcpy") + " (hình) không nối được")
        return self.attach(sock)

    def attach(self, sock):
        """Đọc thông tin hình (mã H.264 + rộng × cao) rồi chạy luồng đọc khung → (rộng, cao)."""
        try:
            sock.settimeout(10)
            codec, w, h = struct.unpack(">III", _recv_exact(sock, 12))
            if codec != 0x68323634: raise RuntimeError(f"scrcpy gửi mã hình lạ {codec:#x}")
            sock.settimeout(None)
            try: sock.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
            except OSError: pass
        except Exception:
            try: sock.close()
            except Exception: pass
            self._kill(); raise
        with self.lock: self.sock = sock; self.w, self.h = w, h
        m = _slice_mem_get(self.serial, w, h) if SLICE_JOIN else None        # 17/11f: máy này + cỡ hình này đã biết chia lát thế nào
        if m: self.multi = bool(m.get("multi")); self.layout = m.get("layout"); self._var = bool(m.get("var"))
        threading.Thread(target=self._reader, args=(sock,), daemon=True).start()
        return w, h

    def _srvlog(self, p):
        try:
            for ln in iter(p.stdout.readline, b""):
                t = ln.decode("utf-8", "replace").strip()
                if t and "CBCMD on" in t:                                  # 06/12g: bản cbsec có lệnh K / B → xin khung khoá / đổi bitrate tại chỗ
                    if self.kind == "cbv" and _CBV_NOB.get(self.serial, 0.0) > time.time(): continue   # 06/12i: cbvideo máy này hỏng khi nhận B → thôi
                    self.cmd_ok = True
                    if time.time() - _CMD_SAID.get(self.serial, 0.0) > 6 * 3600:
                        _CMD_SAID[self.serial] = time.time(); log(f"  [hình {self.serial}] ✓ bộ nén nhận lệnh tại chỗ (khung khoá + bitrate không bật lại)")
                    continue
                if t and "CBSEC " in t:                                   # 04/12: bản vá cbsec báo màn ảo bảo mật có tạo được không (1 dòng / tiến trình)
                    if "CBSEC on" in t:
                        _sec_mark(self.serial, "on")
                        _sec_say(self.serial, "on", f"  [hình {self.serial}] ✓ màn ảo BẢO MẬT đang chạy — {t.split('CBSEC on', 1)[1].strip()[:90]}")
                    elif "CBSEC off" in t and self.sec is not None: sec_bad(self.serial, "máy không cho tạo — " + t.split("CBSEC off", 1)[1].strip()[:110])
                    continue
                if t and self.kind == "cbv" and t.startswith("cbvideo stats:"):
                    cs = _cbv_stat(t)
                    if cs: self.cstat = cs
                    if time.time() - getattr(self, "_cst_log", 0.0) < 600: continue      # 27/11g: thống kê lên Thông số web; nhật ký 10 phút / lần
                    self._cst_log = time.time()
                if t and not self.stopped: log(f"  [{'cbvideo' if self.kind == 'cbv' else 'scrcpy hình'} {self.serial}] {t[:200]}")
        except Exception: pass

    def _emit(self, it, natural=False):
        """it = [dữ liệu, khung khoá?, có SPS/PPS?, pts, [các first_mb]] → gửi 1 khung. natural = khung kết thúc TỰ NHIÊN (gói đầu của khung
           kế đã tới → chắc chắn đủ lát): chỉ khung như vậy mới dùng để học cách chia lát, và phải lặp lại SLICE_CONFIRM khung liền mới tin
           (17/11f — trước: tin ngay khung đầu, kể cả khung bị gửi thiếu do hết giờ chờ → cắt cụt mọi khung sau)."""
        lay = tuple(it[4])
        if len(lay) > 1:
            if natural:
                if lay == self._lay_c: self._lay_n += 1
                else: self._lay_c, self._lay_n = lay, 1
                if self._lay_n >= (SLICE_CONFIRM_VAR if self._var else SLICE_CONFIRM) and self.layout != lay:
                    self.layout = lay; self._var = False; _slice_mem_put(self.serial, self.w, self.h, True, lay, False)
            if time.time() - self._mem_t > 600:                    # còn thấy khung nhiều lát → giữ cái đã nhớ (hết hạn 6 giờ sau lần thấy cuối)
                self._mem_t = time.time(); _slice_mem_put(self.serial, self.w, self.h, True, self.layout, self._var)
        else: self._lay_c, self._lay_n = None, 0
        self._cut_run = 0; self._prev = "emit"
        self.on_au(bytes(it[0]), it[1], it[2], it[3])

    def _unlearn(self, var=False):
        """Bỏ cách chia lát đã tin. var=True: bộ nén chia lát KHÔNG cố định (số lát đổi theo nội dung) → từ giờ không gửi sớm theo cách chia
           nữa, chỉ chốt khung khi khung kế tới / hết giờ chờ."""
        self.layout = None; self._lay_c = None; self._lay_n = 0; self._cut_run = 0
        if var: self._var = True
        _slice_mem_put(self.serial, self.w, self.h, self.multi, None, self._var)

    def _cut(self):
        """Khung thiếu lát / lát lẻ → KHÔNG gửi khung vỡ: báo phiên xem chờ khung khoá kế (đứng hình ≤ ~1 giây thay vì hình nhiễu)."""
        self.cut_in += 1; self._cut_run += 1; self._prev = "cut"
        now = time.time(); c = _SLICE_CUT_SAID.setdefault(self.serial, [0.0, 0]); c[1] += 1
        if now - c[0] > 300:
            log(f"  [hình {self.serial}] {c[1]} khung thiếu lát (máy ảo đang bận / bộ nén gửi dở) → KHÔNG gửi khung vỡ, chờ khung khoá kế")
            c[0] = now; c[1] = 0
        self.on_au(None, False, False, hr_us())

    def _flush(self, held, natural=False):
        """Chốt khung đang ghép. natural=True: gói đầu của khung kế (hoặc gói cấu hình) đã tới → khung chắc chắn đủ lát → gửi; khác cách
           chia đã tin = bộ nén chia lát không cố định → thôi tin. natural=False (hết giờ chờ): thiếu lát cuối theo cách chia ĐÃ TIN → bỏ."""
        lay = self.layout; got = tuple(held[4])
        if lay and got != lay:
            if not natural and got == lay[:len(got)] and self._cut_run + 1 < SLICE_CUT_RUN:
                self._cut(); self._cut_to = True; return          # bỏ vì hết giờ chờ: gói kế là KHUNG MỚI (không phải lát còn thiếu) = bỏ oan → thôi tin cách chia
            self._unlearn(var=True)
        self._emit(held, natural)

    def _reader(self, s):
        ptsm = PtsMap()                                          # 22/12a: pts của máy (giờ chụp khung) → nhịp đều, không dồn theo adb
        cfg = b""; held = None; first = SLICE_JOIN               # 17/11f: khung ĐẦU luôn giữ 1 nhịp (chưa biết bộ nén có chia lát không)
        try:
            while not self.stopped:
                if held is not None:                                 # đang ghép khung nhiều lát: chờ lát kế
                    lay = self.layout
                    hint = lay or self._lay_c                                   # cách chia đã tin, hoặc mới thấy ở khung trước (chưa tin) → chỉ dùng để CHỜ thêm
                    if hint and len(held[4]) < len(hint) and tuple(held[4]) == hint[:len(held[4])]:    # còn thiếu lát → chờ thêm (máy ảo bận)
                        w = max(SLICE_WAIT, SLICE_WAIT_MAX - (hr_mono() - held[5]))
                    else: w = SLICE_WAIT if lay else SLICE_WAIT_NEW
                    try: rd = select.select([s], [], [], w)[0]
                    except (OSError, ValueError): rd = [s]
                    if not rd: self._flush(held); held = None; continue
                pf, n = struct.unpack(">QI", _recv_exact(s, 12))
                data = _recv_exact(s, n)
                if pf & (1 << 63):                                   # gói cấu hình (SPS/PPS) → ghép trước mỗi khung khoá
                    if held is not None: self._flush(held, True); held = None
                    cfg = data
                    d = _sps_dims(cfg)
                    if d and d != (self.w, self.h):                  # máy xoay / đổi cỡ → báo app cỡ mới TRƯỚC khung khoá mới
                        self.w, self.h = d
                        m = _slice_mem_get(self.serial, d[0], d[1]) if SLICE_JOIN else None      # cỡ mới → cách chia lát của cỡ đó (chưa biết → học lại)
                        self.layout = m.get("layout") if m else None; self._var = bool(m and m.get("var"))
                        self._lay_c = None; self._lay_n = 0; self._cut_run = 0
                        if m and m.get("multi"): self.multi = True
                        if self.on_size: self.on_size(*d)
                    continue
                key = bool(pf & (1 << 62)); self.pk_in += 1
                fm = _first_mb(data) if SLICE_JOIN else None
                self._key_seen(key, n); self._over_tick(n, key, bool(fm))      # 22/12f: cỡ khung khoá · lượng hình thật → bù khi bộ nén phát vượt mức
                if fm:                                               # lát TIẾP THEO của cùng 1 khung (16/11k)
                    self.cont_in += 1
                    if not self.multi:
                        self.multi = True; _slice_mem_put(self.serial, self.w, self.h, True, None, self._var)
                        if self.serial not in _SLICE_SAID:
                            _SLICE_SAID.add(self.serial)
                            log(f"  [hình {self.serial}] bộ nén trong máy chia mỗi khung thành nhiều gói → ghép đủ khung rồi mới gửi (hết sọc / nhiễu)")
                    if held is not None:
                        if key and not held[1] and cfg: held[0][0:0] = cfg; held[2] = True      # cờ khung khoá nằm ở lát sau
                        held[0] += data; held[1] = held[1] or key; held[4].append(fm)
                        lay = self.layout
                        if lay:
                            got = tuple(held[4])
                            if got == lay: self._emit(held); held = None                       # đủ lát theo cách chia đã tin → gửi ngay
                            elif got != lay[:len(got)]: self._unlearn(var=True)                 # không khớp → chia lát không cố định, ghép tiếp theo giờ chờ
                        continue
                    if self.layout and self._prev == "emit": self._unlearn(var=True)     # vừa GỬI SỚM mà khung đó còn lát → cách chia đã tin là SAI
                    self._cut_to = False                             # lát còn thiếu tới thật (trễ) → lần bỏ khung vừa rồi là đúng
                    self._cut()                                      # lát lẻ của khung đã gửi / đã bỏ → chờ khung khoá kế
                    continue
                if held is not None: self._flush(held, True); held = None
                if self._cut_to:                                     # vừa bỏ 1 khung "thiếu lát" mà gói kế lại là khung MỚI → khung đó vốn đủ (bộ nén chia
                    self._cut_to = False; self._unlearn(var=True)    # lát không cố định) → thôi tin cách chia, không bỏ oan nữa
                self.frames_in += 1
                au = cfg + data if key and cfg else data; ts = ptsm.map(pf & ((1 << 62) - 1))
                if self.multi or first: held = [bytearray(au), key, key and bool(cfg), ts, [0], hr_mono()]     # [5] = giờ nhận lát đầu (chờ lát)
                else: self.on_au(au, key, key and bool(cfg), ts)
                first = False
        except Exception:
            pass
        if held is not None and not self.stopped:
            try: self._flush(held)
            except Exception: pass
        if not self.stopped:
            log(f"  [hình {self.serial}] scrcpy ngừng gửi hình → bật lại")
            self._kill()                                             # tiến trình dừng → phiên xem tự bật lại hình

    def _kill(self):
        with self.lock:
            s, p, fp = self.sock, self.proc, self.fport
            self.sock = None; self.fport = None
        if p is not None and self.scid and not getattr(self, "_swept", False):   # 16/11k: dọn hẳn bộ scrcpy này TRONG máy (không để 2 bộ nén chạy chồng)
            self._swept = True
            threading.Thread(target=adb, args=(self.serial, "shell", f"pkill -f scid={self.scid:08x}"), kwargs={"timeout": 8}, daemon=True).start()
            if self.sec is not None: sec_root_kill(self.serial, self.sec, f"scid={self.scid:08x}")   # chạy bằng uid 1000 → shell không giết được
        try:
            if s: s.shutdown(socket.SHUT_RDWR)
        except Exception: pass
        try:
            if s: s.close()
        except Exception: pass
        try:
            if p and p.poll() is None: p.kill()
        except Exception: pass
        if fp: threading.Thread(target=adb, args=(self.serial, "forward", "--remove", f"tcp:{fp}"), daemon=True).start()

    def stop(self):
        with self.lock: self.stopped = True
        self._kill()

    def failed_early(self): return False

    def request_key(self):
        """27/11f: cbvideo → xin khung IDR NGAY (1 byte 'K' qua socket hình; cbvideo gọi MediaCodec PARAMETER_KEY_REQUEST_SYNC_FRAME).
           06/12g: scrcpy bản cbsec (báo "CBCMD on") cũng hiểu 'K'. scrcpy gốc không có lệnh này → False (phiên tự bật lại bộ nén như cũ)."""
        if self.kind != "cbv" and not self.cmd_ok: return False
        s = self.sock
        if not s: return False
        dip = KEY_DIP > 0 and self.ov and self.cmd_ok and self.kind == "scrcpy" and self.kbps >= 1000 and self.frames_in > 30
        if dip:                                                          # 22/12f (như máy thật 21/12r10): khung khoá to → xin ở mức thấp, thấy khung khoá là trả lại ngay
            t = time.monotonic(); self._ov_w = None; self._ov_skip = t + KEY_DIP_MAX_S + OVER_WIN
            if self._send_b(s, self._kout(self.kbps) * KEY_DIP): self._dip_t = t
        try:
            with self._cmd_lk: s.sendall(b"K")
        except OSError: return False
        if self.cmd_ok: self.t_cmd = time.time()
        return True

    def set_rate(self, kbps):
        """06/12g: đổi bitrate TẠI CHỖ ('B' + int32 bit/giây — MediaCodec PARAMETER_KEY_VIDEO_BITRATE), không bật lại bộ nén.
           Chỉ scrcpy bản cbsec đã báo "CBCMD on"; còn lại → False (phiên bật lại bộ nén như cũ).
           06/12i: cbvideo (Android 9) bản mới cũng báo "CBCMD on K B" → nhận B (openh264 đổi bitrate tại chỗ); cbvideo cũ không báo → không gửi."""
        if not self.cmd_ok or self.stopped: return False
        p, s = self.proc, self.sock
        if not s or p is None or p.poll() is not None: return False
        if not self._send_b(s, self._kout(kbps)): return False
        self.kbps = int(kbps); self.t_cmd = time.time()
        self._ov_w = None; self._ov_skip = time.monotonic() + OVER_WIN    # 22/12f: bộ nén cần chút thời gian nhận mức mới → chưa đo ngay
        return True

    def _key_seen(self, key, n):
        """22/12f (như máy thật 21/12r10): gọi cho mỗi gói khung bộ nén gửi ra: ghi cỡ khung khoá; đang hạ mức để xin khung khoá thì trả lại mức
           khi khung khoá đã ra / quá giờ."""
        t0 = self._dip_t
        if key:
            if t0: self.kf_dip = n // 1024
            else: self.kf_kb = n // 1024
        if t0 and (key or time.monotonic() - t0 > KEY_DIP_MAX_S):
            self._dip_t = 0.0; s = self.sock
            if s and not self.stopped: self._send_b(s, self._kout(self.kbps))

    def _send_b(self, s, k):
        """Gói lệnh B xuống bộ nén: k kbps (kẹp 100–60000). True = đã gửi."""
        try:
            with self._cmd_lk: s.sendall(b"B" + struct.pack(">i", max(100, min(60000, int(k))) * 1000))
            return True
        except (OSError, ValueError): return False

    def _kout(self, kbps):
        """22/12f: mức gửi THẬT xuống bộ nén cho mức danh nghĩa kbps (bộ nén phát vượt → gửi thấp hơn). Không bù → y như cũ."""
        return max(100, int(round(kbps * self._over))) if self._over < 1.0 and kbps >= OVER_MIN_K else int(kbps)

    def _over_tick(self, nbytes, key=False, cont=False, now=None):
        """22/12f (như máy thật 21/12r9): gọi cho mỗi gói khung bộ nén gửi ra (luồng đọc khung). Đủ 1 cửa sổ OVER_WIN thì so lượng hình thật
           với mức phiên xin (self.kbps) → đổi hệ số bù + gửi lệnh B. Không tính khung khoá + các lát tiếp của nó (MuMu chia lát) và gói to nhất
           cửa sổ; cửa sổ ít gói → bỏ, giữ hệ số. Không đụng t_cmd: lệnh bù đi thường xuyên, phiên ngắt gần lúc đó không bị đổ lỗi cho bản cbsec."""
        try:
            if not (OVER_ON and self.ov and self.cmd_ok and self.kbps >= OVER_MIN_K) or self.kind != "scrcpy" or self.stopped: return
            if key or (cont and self._ov_kc): self._ov_kc = True; return
            self._ov_kc = False
            t = time.monotonic() if now is None else now
            if t < self._ov_skip or self._dip_t: return
            w = self._ov_w
            if w is None: self._ov_w = [t, nbytes, 1, nbytes]; return
            dt = t - w[0]
            if dt < OVER_WIN:
                w[1] += nbytes; w[2] += 1; w[3] = max(w[3], nbytes); return
            self._ov_w = [t, nbytes, 1, nbytes]
            if w[2] < OVER_PK or dt > OVER_WIN * 2: return
            k, old = self.kbps, self._over
            m = (w[1] - w[3]) * w[2] / (w[2] - 1) * 8 / 1000.0 / dt
            new = over_next(old, k, m)
            if abs(new - old) < old * 0.04 and not (new >= 1.0 > old): return
            s = self.sock
            if not s: return
            self._over = new
            if not self._send_b(s, self._kout(k)): self._over = old; return
            self._ov_w = None; self._ov_skip = t + OVER_WIN
            over_put(self.serial, new)
            if abs(new - self._ov_log[1]) >= 0.1 and t - self._ov_log[0] >= 60:
                self._ov_log = (t, new)
                log(f"  [hình {self.serial}] bộ nén ra {m:.0f} kbps khi chỉ xin {k} → bù còn {new * 100:.0f} %")
        except Exception: pass


# GIỮ CÚ BẤM (MẶC ĐỊNH TẮT): nhận "đặt ngón" → chờ tối đa TAP_HOLD giây xem có "nhấc ngón" không. Có → gửi đặt + nhấc
# LIỀN NHAU vào máy = 1 cú bấm chắc chắn (mạng khách giật làm lệnh "nhấc" tới trễ > 0,4 giây → Android hiểu là BẤM GIỮ).
# Kéo / vuốt (nhích quá TAP_SLOP điểm) thì gửi ngay; giữ yên quá TAP_HOLD thì gửi "đặt ngón".
# 09/11 17:45 TẮT mặc định: mọi "đặt ngón" đứng yên bị trễ tới lúc nhấc tay (tối đa TAP_HOLD) → chơi game trên điện thoại
# (nút nhảy, cần điều khiển Roblox) thấy trễ. Lỗi "bấm app không mở" hôm 09/11 thật ra do MuMu "giữ app chạy nền"
# (app_keptlive, xem phonectl.py), không phải do cú bấm. Muốn bật lại: TAP_HOLD_MS=250 trong cloudphone.conf.
try: TAP_HOLD = max(0.0, min(0.5, float(str(C.get("TAP_HOLD_MS", "0")).strip() or 0) / 1000.0))
except Exception: TAP_HOLD = 0.0
TAP_SLOP = 16        # điểm ảnh của máy (≈ 1,5 mm trên màn 1080p): nhích ít hơn vẫn tính là bấm
LATE_UP = 0.35       # nhả tay tới máy chủ trễ hơn mức này (không nhích) → đếm "chạm trễ" để báo trong nhật ký
# 12/12j · #127: mạng khách giật (4G, UDP mất gói rồi gửi lại) → nhiều lệnh "kéo" của 1 ngón tới máy chủ DỒN 1 CỤC → scrcpy bơm
# vào máy cùng 1 mili giây (giờ của sự kiện = lúc bơm) rồi im lâu → Android tính đà vuốt sai / bằng 0 (2 mẫu cách > 40 ms = coi như
# ngón đã dừng) → vuốt màn đa nhiệm "mãi không qua được app khác", danh sách thả tay không trôi. Giờ: lệnh kéo dồn cục được giãn ra
# ≈ nhịp gửi thật của máy khách (đo trong 0,2 giây gần nhất, 4–14 ms/lệnh); mỗi lệnh chờ tối đa TOUCH_PACE_MS kể từ lúc tới.
# Mạng êm (lệnh tới đều) → không chờ gì. TOUCH_PACE_MS=0 để tắt.
try: TOUCH_PACE = max(0.0, min(0.1, float(str(C.get("TOUCH_PACE_MS", "40")).strip() or 0) / 1000.0))
except Exception: TOUCH_PACE = 0.04
# 12/12j · #123: tắt viên "Shell đã dán từ bảng nhớ tạm" của Android 12+ (hiện sau mỗi chữ có dấu máy chủ dán vào). CLIPN_OFF=0 để giữ.
CLIPN_OFF = str(C.get("CLIPN_OFF", "1")).strip().lower() not in ("0", "off", "false", "no")
_CLIPN = set()                            # máy đã tắt viên đó trong lần chạy này

# MÀN ẢO (Android 14/15, máy MuMu): mỗi luồng hình scrcpy là 1 màn hình ảo trong máy. Android có lúc mở app lên MÀN ẢO
# thay vì màn chính → khách bấm app chỉ thấy icon phóng to rồi thôi (app chạy trên màn không ai thấy, lỗi khách báo 09/11).
# Sau mỗi cú bấm (1,2 giây) + 15 giây/lần: app thường nào nằm ở màn khác #0 → đưa về màn chính. DISPLAY_FIX=0 để tắt.
DISPLAY_FIX = str(C.get("DISPLAY_FIX", "1")).strip().lower() not in ("0", "off", "false", "no")
_TASK_RE = re.compile(r"\s+\* Task\{\S+ #(\d+) type=standard A=\d+:(\S+)")



_AUDIO_ACTIVE = {}                        # 05/12c · H: serial → ScrcpyAudio đang chạy (phiên mới đóng cái cũ của cùng máy)
_AUDIO_LOCK = threading.Lock()
_SILENCE_SEEN = set()                     # 05/12d: serial đã chạy lượt im loa kèm settings=True trong đời tiến trình
_SILENCE_LOCK = threading.Lock()


def audio_streams_parse(text):
    """05/12d: đọc phần 'Stream volumes' của `dumpsys audio` → dict {'STREAM_X': {'muted', 'min', 'max', 'vol', 'cur', 'devs'}}.
       Chịu được Android 9 (thiếu streamVolume: / Devices: / Muted Internally:) và hậu tố \\NNN trong Current:."""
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


def silence_plan(streams):
    """05/12d: lập danh sách (stream_id, min_level) cần hạ để loa máy luôn im.
       Bỏ qua luồng đang ra remote_submix (đang bắt tiếng); không đoán nếu không đọc được chỉ số."""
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


def silence_cmd(plan, settings=False):
    """05/12d: ghép 1 lệnh shell (quyền shell, không cần su) hạ các luồng trong `plan` về Min.
       Luồng nhạc (3) bọc bảo vệ đua bằng `pgrep -f 'com[.]genymobile[.]scrcpy[.]Server.*audio=true'` (dấu [.] chống tự khớp sh)."""
    parts = []
    for sid, lv in (plan or ()):
        sid, lv = int(sid), int(lv)
        set_c = f"cmd media_session volume --stream {sid} --set {lv} >/dev/null 2>&1 || media volume --stream {sid} --set {lv} >/dev/null 2>&1"
        if sid == 3:
            parts.append(f"pgrep -f '{SILENCE_PGREP_PAT}' >/dev/null 2>&1 || ({set_c})")
        else:
            parts.append(set_c)
    if settings:
        for k in ("sound_effects_enabled", "haptic_feedback_enabled", "lockscreen_sounds_enabled", "dtmf_tone", "vibrate_when_ringing"):
            parts.append(f"settings put system {k} 0 2>/dev/null")
        parts.append("settings put secure charging_sounds_enabled 0 2>/dev/null")
        parts.append("settings put global charging_sounds_enabled 0 2>/dev/null")
        for pkg in CLOCK_PKGS:
            parts.append(f"cmd appops set {pkg} PLAY_AUDIO ignore 2>/dev/null")
    parts.append("true")
    return "; ".join(parts)


def silence_now(serial, settings=False):
    """05/12d: đọc `dumpsys audio` của máy `serial` → lập kế hoạch → hạ mọi luồng loa còn > Min. Không bao giờ ném lỗi."""
    try:
        if not IM_LOA or not serial:
            return {"set": [], "ok": True, "err": ""}
        code, out, err = adb(serial, "shell", SILENCE_DUMPSYS_CMD, timeout=20)
        if code != 0 and not (out or "").strip():
            return {"set": [], "ok": False, "err": (err or f"adb rc={code}")[:120]}
        streams = audio_streams_parse(out)
        plan = silence_plan(streams)
        if not plan and not settings:
            return {"set": [], "ok": True, "err": ""}
        cmd = silence_cmd(plan, settings=settings)
        c2, _, e2 = adb(serial, "shell", cmd, timeout=30)
        return {"set": list(plan), "ok": c2 == 0, "err": "" if c2 == 0 else (e2 or f"adb rc={c2}")[:120]}
    except Exception as e:
        return {"set": [], "ok": False, "err": str(e)[:120]}


def _adb_online_serials():
    """05/12d: đọc `adb devices` → danh sách serial ở trạng thái `device`."""
    try:
        r = subprocess.run([ADB, "devices"], capture_output=True, timeout=15, creationflags=NOWIN)
        out = (r.stdout or b"").decode("utf-8", "replace")
    except Exception:
        return []
    res = []
    for ln in out.splitlines()[1:]:
        p = ln.split()
        if len(p) >= 2 and p[1] == "device":
            res.append(p[0])
    return res


def _silence_once(seen=None):
    """05/12d: 1 lượt quét im loa mọi máy đang cắm (song song ≤ 4 máy; lần đầu thấy serial → settings=True)."""
    if not IM_LOA:
        return 0, 0
    s_seen = _SILENCE_SEEN if seen is None else seen
    serials = _adb_online_serials()
    if not serials:
        return 0, 0
    from concurrent.futures import ThreadPoolExecutor

    def one(sr):
        with _SILENCE_LOCK:
            first = sr not in s_seen
        r = silence_now(sr, settings=first)
        if r.get("ok"):
            with _SILENCE_LOCK:
                s_seen.add(sr)
        return r

    changed_devs = 0
    changed_streams = 0
    with ThreadPoolExecutor(max_workers=4) as ex:
        for r in ex.map(one, serials):
            n_set = len(r.get("set") or ())
            if n_set > 0:
                changed_devs += 1
                changed_streams += n_set
    if changed_streams > 0:
        log(f"🔇 im loa: {changed_devs} máy · đã hạ {changed_streams} luồng")
    return changed_devs, changed_streams


def _silence_loop():
    """05/12d: luồng nền giữ im loa mọi máy (MuMu / LDPlayer / máy thật) — lượt đầu sau 20 giây, rồi mỗi SILENCE_EVERY giây."""
    time.sleep(20)
    while True:
        try:
            _silence_once()
        except Exception:
            pass
        time.sleep(SILENCE_EVERY)


class ScrcpyAudio:
    """05/12d · 05/12c · H: bắt tiếng Opus từ Android ≥ 11 bằng tiến trình scrcpy-server 2.4 riêng (video=false audio=true control=false).
       Luồng scrcpy: 1 byte giả (0x00) → codec id u32 (0x6f707573 = opus · 0 = tắt tiếng · 1 = lỗi) → mỗi gói 12 byte đầu
       (pts_flags u64: bit63 = gói cấu hình OpusHead, size u32) + dữ liệu. Gói cấu hình → on_info · gói thường → on_pkt.
       Sau khi REMOTE_SUBMIX nối xong: nâng mức đường bắt tiếng lên tối đa (kiểm lại mỗi 30 giây); lúc dừng cho MỌI máy:
       đặt STREAM_MUSIC về 0 TRƯỚC khi tắt scrcpy, sau ~1,5 giây gọi silence_now để loa luôn ở mức thấp nhất."""

    VOL_CHECK_EVERY = 30.0
    POST_SILENCE_DELAY = 1.5

    def __init__(self, serial, on_info, on_pkt, on_end=None, bitrate=AUDIO_BITRATE, real=False, boost=True):
        self.serial = serial
        self.on_info = on_info
        self.on_pkt = on_pkt
        self.on_end = on_end
        self.bitrate = max(16000, min(256000, int(bitrate or AUDIO_BITRATE)))
        self.real = bool(real) or scrcpy_short_args(serial)
        self.proc = None; self.sock = None; self.fport = None; self.stopped = False; self._dead = False
        self.lock = threading.Lock(); self.scid = 0; self.pk_in = 0; self.head = None
        self.off_reason = ""; self.started = 0.0; self._vol_raised = False; self._swept = False; self._post_sil_done = False
        self.boost = bool(boost); self.vol_set = 0                 # boost: nâng mức đường bắt tiếng lúc REMOTE_SUBMIX mở (đo CI: mặc định chỉ ≈ −33 dB)

    def start(self):
        self.started = time.time()
        with _AUDIO_LOCK:
            old = _AUDIO_ACTIVE.get(self.serial)
            _AUDIO_ACTIVE[self.serial] = self
        if old is not None and old is not self:
            try: old.stop()
            except Exception: pass
        if not ensure_jar(): raise RuntimeError("thiếu scrcpy-server")
        push_jar(self.serial)
        return self._launch()

    def _launch(self):
        scid = random.randint(1, 0x7FFFFFFF); self.scid = scid
        cmd = scrcpy_audio_cmd(JAR_DEV, scid, self.bitrate, short=self.real)
        with self.lock:
            if self.stopped: raise RuntimeError("đã dừng")
            self.proc = subprocess.Popen([ADB, "-s", self.serial, "shell", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                         stdin=subprocess.DEVNULL, creationflags=NOWIN)
        threading.Thread(target=self._srvlog, args=(self.proc,), daemon=True).start()
        code, out, err = adb(self.serial, "forward", "tcp:0", f"localabstract:scrcpy_{scid:08x}", timeout=10)
        with self.lock: self.fport = int(out.strip()) if out.strip().isdigit() else None
        if not self.fport:
            self._kill()
            raise RuntimeError("forward tiếng: " + (err or out)[-160:])
        t0 = time.time(); sock = None
        while time.time() - t0 < 8 and not self.stopped:
            if self.proc.poll() is not None: break
            try:
                s = socket.create_connection(("127.0.0.1", self.fport), timeout=2); s.settimeout(3)
                if s.recv(1) == b"\x00": sock = s; break
                s.close()
            except OSError: pass
            time.sleep(0.15)
        if not sock:
            self._kill(); raise RuntimeError("scrcpy (tiếng) không nối được")
        return self.attach(sock)

    def _real_music_vol(self, up):
        """05/12d · 05/12c · đo thật trên máy ảo CI + S10 thật:
           · STREAM_MUSIC = 0 → tiếng bắt qua REMOTE_SUBMIX câm hẳn (RMS 0) → phải nâng mức lúc bắt tiếng.
           · Android giữ âm lượng RIÊNG cho từng đường ra: lúc REMOTE_SUBMIX mở, đổi âm lượng chỉ đổi mức của đường bắt tiếng.
           · Lúc bắt tiếng: nâng đường bắt tiếng lên TỐI ĐA (tiếng gốc của game; khách tự chỉnh to / nhỏ ở máy khách).
           · Lúc dừng (MỌI máy, không chỉ máy thật): đặt nhạc = 0 TRƯỚC khi tắt scrcpy, sau đó ~1,5 giây gọi silence_now."""
        if SELFTEST or not self.boost: return
        try:
            if up:
                # 05/12d (nghiệm thu): CHỈ nâng khi phiên bắt tiếng còn sống. scrcpy tiếng đã thoát (nhạc về loa) → KHÔNG nâng,
                # tránh bật loa máy lên tối đa. Lúc đang bắt, đổi mức chỉ đổi đường remote_submix (đo S10 + CI Android 12 / 15).
                if not self._capture_alive():
                    return
                _, out, _ = adb(self.serial, "shell", "cmd media_session volume --stream 3 --get 2>/dev/null || media volume --stream 3 --get 2>/dev/null", timeout=5)
                m = re.search(r"volume\s+is\s+(\d+)", out or "", re.IGNORECASE)
                mx = re.search(r"range\s*\[\s*\d+\s*\.\.\s*(\d+)\s*\]", out or "", re.IGNORECASE)
                top = int(mx.group(1)) if mx else AUDIO_VOL_TOP
                if not 1 <= top <= 100: top = AUDIO_VOL_TOP
                self._vol_raised = True                              # 05/12d: MỌI máy đều hạ về 0 khi dừng (kể cả khi mức đã tối đa sẵn)
                if not m or int(m.group(1)) < top:
                    adb(self.serial, "shell", f"cmd media_session volume --stream 3 --set {top} 2>/dev/null || media volume --stream 3 --set {top} 2>/dev/null || true", timeout=5)
                    self.vol_set = top
            elif self._vol_raised:
                self._vol_raised = False
                adb(self.serial, "shell", "cmd media_session volume --stream 3 --set 0 2>/dev/null || media volume --stream 3 --set 0 2>/dev/null || true", timeout=5)
        except Exception:
            pass

    def _capture_alive(self):
        """05/12d (nghiệm thu): phiên bắt tiếng còn sống (chưa dừng, tiến trình scrcpy tiếng chưa thoát).
           Không dựa vào dòng `Devices:` của dumpsys audio: Android 15 (CI) vẫn ghi speaker dù tiếng đang đi remote_submix."""
        if self.stopped or self._dead:
            return False
        p = self.proc
        try:
            return p is None or p.poll() is None
        except Exception:
            return False

    def _vol_watch(self):
        """05/12d: trong lúc đang bắt tiếng, cứ VOL_CHECK_EVERY (30 giây) kiểm lại mức remote_submix; nếu < tối đa thì đặt lại tối đa."""
        if SELFTEST or not self.boost: return
        step = min(0.5, max(0.01, float(self.VOL_CHECK_EVERY)))
        while not self.stopped and not self._dead:
            t_end = time.monotonic() + float(self.VOL_CHECK_EVERY)
            while not self.stopped and not self._dead and time.monotonic() < t_end:
                time.sleep(min(step, max(0.01, t_end - time.monotonic())))
            if self.stopped or self._dead:
                break
            try:
                self._real_music_vol(True)
            except Exception:
                pass

    def attach(self, sock, start_thread=True):
        """Đọc mã codec u32 (0x6f707573 = opus · 0 = tắt tiếng · 1 = lỗi) rồi chạy luồng đọc gói Opus. Trả True nếu bắt được tiếng."""
        try:
            sock.settimeout(8)
            codec = struct.unpack(">I", _recv_exact(sock, 4))[0]
            if codec == 0:
                self.off_reason = "Máy không bật thu âm (codec=0)"
                self._emit_info({"off": self.off_reason})
                try: sock.close()
                except Exception: pass
                self._kill()
                return False
            if codec == 1:
                self.off_reason = "Máy báo lỗi cấu hình thu âm (codec=1)"
                self._emit_info({"off": self.off_reason})
                try: sock.close()
                except Exception: pass
                self._kill()
                return False
            if codec != AUDIO_CODEC_OPUS:
                raise RuntimeError(f"scrcpy gửi mã tiếng lạ {codec:#x}")
            sock.settimeout(None)
        except Exception:
            try: sock.close()
            except Exception: pass
            self._kill(); raise
        with self.lock: self.sock = sock
        if self.boost and self.proc is not None:
            self._real_music_vol(True)
        if start_thread:
            threading.Thread(target=self._reader, args=(sock,), daemon=True).start()
            if self.boost and not SELFTEST and self.proc is not None:
                threading.Thread(target=self._vol_watch, daemon=True).start()
        return True

    def _emit_info(self, info):
        if self.on_info:
            try: self.on_info(info)
            except Exception: pass

    def _srvlog(self, p):
        try:
            for ln in iter(p.stdout.readline, b""):
                t = ln.decode("utf-8", "replace").strip()
                if t and not self.stopped: log(f"  [scrcpy tiếng {self.serial}] {t[:200]}")
        except Exception: pass

    def _reader(self, s):
        err = None
        try:
            while not self.stopped:
                pf, n = struct.unpack(">QI", _recv_exact(s, 12))
                if n > 256 * 1024: raise ValueError(f"gói tiếng quá lớn ({n})")
                data = _recv_exact(s, n) if n else b""
                if pf & (1 << 63):                                   # gói cấu hình OpusHead → gửi qua AUDIO_INFO.head (base64)
                    self.head = data
                    self._emit_info({"codec": "opus", "rate": 48000, "ch": 2, "head": base64.b64encode(data).decode("ascii")})
                    continue
                if self.head is None:
                    self.head = AUDIO_DEFAULT_HEAD
                    self._emit_info({"codec": "opus", "rate": 48000, "ch": 2, "head": base64.b64encode(self.head).decode("ascii")})
                pts_us = pf & ((1 << 62) - 1)
                self.pk_in += 1
                if self.on_pkt and data:
                    self.on_pkt(pts_us, data)
        except Exception as e:
            err = e
        if not self.stopped:
            self._kill()
            if self.on_end:
                try: self.on_end(err)
                except Exception: pass

    def _kill(self):
        self._dead = True
        was_raised = self._vol_raised
        if self._vol_raised:
            self._real_music_vol(False)                              # đặt STREAM_MUSIC=0 TRƯỚC khi tắt scrcpy → không lọt tiếng ra loa
        with self.lock:
            s, p, fp = self.sock, self.proc, self.fport
            self.sock = None; self.fport = None
            do_post_sil = (not self._post_sil_done) and self.boost and (not SELFTEST) and IM_LOA and (was_raised or p is not None)
            if do_post_sil:
                self._post_sil_done = True
        with _AUDIO_LOCK:
            if _AUDIO_ACTIVE.get(self.serial) is self:
                _AUDIO_ACTIVE.pop(self.serial, None)
        if p is not None and self.scid and not self._swept:          # dọn tiến trình scrcpy tiếng trong máy (không để mồ côi)
            self._swept = True
            threading.Thread(target=adb, args=(self.serial, "shell", f"pkill -f scid={self.scid:08x}"), kwargs={"timeout": 8}, daemon=True).start()
        try:
            if s: s.shutdown(socket.SHUT_RDWR)
        except Exception: pass
        try:
            if s: s.close()
        except Exception: pass
        try:
            if p and p.poll() is None: p.kill()
        except Exception: pass
        if fp: threading.Thread(target=adb, args=(self.serial, "forward", "--remove", f"tcp:{fp}"), daemon=True).start()
        if do_post_sil:
            def _after_stop(sr=self.serial, delay=float(self.POST_SILENCE_DELAY)):
                if delay > 0:
                    time.sleep(delay)
                silence_now(sr, settings=False)
            threading.Thread(target=_after_stop, daemon=True).start()

    def stop(self):
        with self.lock: self.stopped = True
        self._kill()


def fix_displays(serial):
    """App lỡ mở trên màn hình ảo → đưa về màn chính #0. Trả về [(gói, màn)] đã đưa về. Không bao giờ ném lỗi."""
    try:
        code, out, _ = adb(serial, "shell", "dumpsys activity activities | grep -e '^Display #' -e 'type=standard A=' -e '^ActivityTaskSupervisor'",
                           timeout=12)
        if code != 0 or not out: return []
        moved, disp = [], 0
        for ln in out.splitlines():
            if ln.startswith("ActivityTaskSupervisor"): break
            m = re.match(r"Display #(\d+)", ln)
            if m: disp = int(m.group(1)); continue
            m = _TASK_RE.match(ln)
            if m and disp != 0:
                adb(serial, "shell", f"am display move-stack {m.group(1)} 0", timeout=10)
                moved.append((m.group(2), disp))
        return moved
    except Exception:
        return []


class Control:
    """Chạm / phím / chữ → máy Android qua scrcpy-server 2.4 (chỉ điều khiển). Mọi lệnh đi qua 1 hàng đợi + 1 luồng gửi
       (không bao giờ chặn vòng chính), giữ đúng thứ tự; chữ có dấu dán qua bộ nhớ copy và chờ máy dán xong rồi mới gửi tiếp."""
    dfix = True                                             # 27/11e: canh "app mở nhầm màn ảo" (Android 9 không có lỗi này → tắt, đỡ dumpsys nặng sau mỗi cú bấm)

    def __init__(self, serial, on_clip, dfix=True):
        self.serial, self.on_clip, self.dfix = serial, on_clip, bool(dfix)
        self.sock = None; self.proc = None; self.fport = None; self.ready = threading.Event(); self.dead = False
        self.q = queue.Queue(maxsize=4000); self.lock = threading.Lock()
        self.nat = None; self.vw = self.vh = 0; self.mode = "scrcpy"; self.down = {}
        self.seq = 1; self.retrying = False; self.nat_t = 0.0
        self.tlock = threading.Lock(); self.held = {}; self.active = set(); self.hgen = 0      # cú bấm đang giữ chờ "nhấc ngón"
        self.n_tap = 0; self.n_late = 0; self.stat_t = time.time(); self.dpos = {}
        self.dfix_at = 0.0; self.dfix_busy = False                                              # đưa app từ màn ảo về màn chính
        self.miss_t = 0.0; self.miss_log = 0.0; self.n_miss = 0; self.miss_same = 0             # scrcpy bỏ cú chạm vì sai cỡ màn hình
        self.fg = ""; self.fg_t = 0.0; self.fg_ic = ""                                                           # 17/11e: app đang mở (để dán vào Termux)
        self.lw = {}; self.tw = {}; self.tiv = 0.007; self.n_pace = 0                            # 12/12j · #127: giờ gửi lệnh trước của từng ngón · nhịp tới
        self.rot_t = 0.0                                                                        # 12/12j · #127: lúc thấy máy đang xoay (hình chưa kịp xoay theo)

    # ---------- khởi động (luồng nền) ----------
    def start(self):
        threading.Thread(target=self._writer, daemon=True).start()
        if SELFTEST:
            self.mode = "none"; self.ready.set(); return
        if DISPLAY_FIX and self.dfix: threading.Thread(target=self._dfix_loop, daemon=True).start()
        try:
            adb_ready(self.serial, 12)                      # máy vừa "offline" (đang cài app sẵn / adb vừa nối lại) → chờ, đừng hỏng ngay
            self.nat = device_size(self.serial); self.nat_t = time.time()
            if self.dead: return self._cleanup()
            self._open_scrcpy()
            self.mode = "scrcpy"; self.ready.set()
            self._clipn_off()
        except Exception as e:
            if self.dead: return self._cleanup()
            log(f"  [điều khiển {self.serial}] scrcpy lỗi ({str(e).strip()[:160]}) → tạm dùng lệnh input, đang nối lại scrcpy…")
            self._cleanup(keep_queue=True); self.mode = "input"; self.ready.set()
            self._kick_retry()

    def _open_scrcpy(self):
        """Bật scrcpy-server 2.4 (chỉ điều khiển) trong máy + nối socket điều khiển. Lỗi → RuntimeError (phần dở dang: _cleanup)."""
        if not ensure_jar(): raise RuntimeError("thiếu scrcpy-server")
        push_jar(self.serial)
        if self.dead: raise RuntimeError("đã dừng")
        if True:
            scid = random.randint(1, 0x7FFFFFFF)
            cmd = (f"CLASSPATH={JAR_DEV} app_process / com.genymobile.scrcpy.Server 2.4 scid={scid:08x} log_level=warn "
                   "video=false audio=false control=true tunnel_forward=true send_device_meta=false cleanup=false "
                   "clipboard_autosync=true power_on=false")
            with self.lock:
                if self.dead: raise RuntimeError("đã dừng")
                self.proc = subprocess.Popen([ADB, "-s", self.serial, "shell", cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                             stdin=subprocess.DEVNULL, creationflags=NOWIN)
            threading.Thread(target=self._srvlog, args=(self.proc,), daemon=True).start()
            code, out, err = adb(self.serial, "forward", "tcp:0", f"localabstract:scrcpy_{scid:08x}", timeout=10)
            with self.lock: self.fport = int(out.strip()) if out.strip().isdigit() else None
            if self.dead: raise RuntimeError("đã dừng")
            if not self.fport: raise RuntimeError("forward: " + (err or out)[-200:])
            t0 = time.time(); sock = None
            while time.time() - t0 < 8 and not self.dead:
                try:
                    s = socket.create_connection(("127.0.0.1", self.fport), timeout=2)
                    s.settimeout(3)
                    if s.recv(1) == b"\x00":
                        s.settimeout(3); s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)   # gửi treo > 3 s → coi như hỏng
                        sock = s; break
                    s.close()
                except OSError:
                    pass
                time.sleep(0.15)
            if self.dead:
                if sock: sock.close()
                raise RuntimeError("đã dừng")
            if not sock: raise RuntimeError("scrcpy không nối được")
            with self.lock: self.sock = sock
            threading.Thread(target=self._reader, args=(sock,), daemon=True).start()

    def _clipn_off(self):
        """12/12j · #123: Android 12+ hiện viên "Shell đã dán từ bảng nhớ tạm" sau MỖI lần máy chủ dán chữ có dấu → khách gõ tiếng Việt thấy
           viên đó nhảy liên tục đè lên màn, tưởng chữ vào "ô dán". Tắt thông báo đó 1 lần cho mỗi máy (chỉ khi chưa ai đặt: khách tự bật
           lại trong Cài đặt › Quyền riêng tư thì giữ nguyên). Thử thật MuMu Android 15 12/12: tắt rồi chữ vẫn dán đúng ô, hết viên."""
        if SELFTEST or not CLIPN_OFF or self.serial in _CLIPN: return
        _CLIPN.add(self.serial)
        def run():
            try:
                rc, out, _ = adb(self.serial, "shell", "v=$(settings get secure clipboard_show_access_notifications); "
                                 "[ x$v = xnull ] && settings put secure clipboard_show_access_notifications 0; echo $v", timeout=10)
                if rc != 0: _CLIPN.discard(self.serial); return
                if (out or "").strip() == "null":
                    log(f"  [điều khiển {self.serial}] đã tắt viên \"đã dán từ bảng nhớ tạm\" (Android 12+ hiện sau mỗi chữ có dấu)")
            except Exception:
                _CLIPN.discard(self.serial)
        threading.Thread(target=run, daemon=True).start()

    def _kick_retry(self):
        """Đang chạm bằng lệnh input (chậm, adb hỏng là mất chạm) → luồng nền thử nối lại scrcpy cho tới khi được."""
        with self.lock:
            if self.retrying or self.dead: return
            self.retrying = True
        threading.Thread(target=self._retry_loop, daemon=True).start()

    def _retry_loop(self):
        delay = 2.0
        try:
            while not self.dead and self.mode == "input":
                time.sleep(delay); delay = min(delay * 2, 20.0)
                if self.dead: break
                try:
                    if not adb_ready(self.serial, 10): continue
                    if not self.nat: self.nat = device_size(self.serial); self.nat_t = time.time()
                    self._open_scrcpy()
                    if self.dead: break
                    with self.tlock: self.held.clear(); self.active.clear()
                    self.mode = "scrcpy"; self.down.clear(); self.lw.clear(); self.tw.clear()
                    log(f"  [điều khiển {self.serial}] đã nối lại scrcpy → chạm nhanh trở lại")
                    self._clipn_off()
                    return
                except Exception:
                    self._cleanup(keep_queue=True)
        finally:
            with self.lock: self.retrying = False
            if self.dead: self._cleanup()

    def _srvlog(self, p):
        try:
            for ln in iter(p.stdout.readline, b""):
                s = ln.decode("utf-8", "replace").strip()
                if not s or self.dead: continue
                if "different device size" in s:             # "Ignore touch event, it was generated for a different device size"
                    self._size_miss(); continue
                log(f"  [scrcpy {self.serial}] {s[:200]}")
        except Exception: pass

    # scrcpy BỎ cú chạm khi cỡ màn hình gửi kèm ≠ cỡ máy đang có (máy đổi độ phân giải, wm size cũ trong bộ nhớ 10 phút, máy vừa
    # khởi động…) → khách bấm không ăn (log 09/11 win5 cổng 16864 lặp lại hàng loạt). Giờ: thấy cảnh báo đó → đo lại cỡ màn hình ngay.
    def _size_miss(self):
        self.n_miss += 1; now = time.time()
        if now - self.miss_t < 1.5: return
        self.miss_t = now
        threading.Thread(target=self._size_refresh, daemon=True).start()

    def _size_refresh(self):
        same = lambda a, b: bool(a) and bool(b) and sorted(a) == sorted(b)
        old = self.nat
        _devsize.pop(self.serial, None)
        try: n = device_size(self.serial)
        except Exception: n = None
        if not n or same(n, old):                                # wm size vẫn ra số cũ → hỏi cỡ màn hình đang hiện (dumpsys)
            try: n2 = device_size_cur(self.serial)
            except Exception: n2 = None
            if n2: n = n2
            vw, vh = self.vw, self.vh
            if n2 and vw and vh and n2[0] != n2[1]:
                if (n2[0] > n2[1]) != (vw > vh):
                    # 12/12j · #127: máy ĐÃ XOAY mà hình chưa kịp xoay theo → scrcpy bỏ cú chạm vẽ trên hình cũ là ĐÚNG, không phải
                    # scrcpy nhớ cỡ cũ → không đếm (trước: cứ 2 lần xoay là hạ xuống lệnh input chậm — vào đa nhiệm từ game ngang,
                    # vuốt không ăn). Lệch hướng quá 8 giây (hình không bao giờ xoay theo) → đếm như cũ.
                    now = time.time()
                    if not self.rot_t: self.rot_t = now
                    if now - self.rot_t < 8:
                        self.nat = n2; self.nat_t = now
                        return
                else:
                    self.rot_t = 0.0
        if n: self.nat = n; self.nat_t = time.time()
        if n and not same(n, old):
            self.miss_same = 0
        else:
            self.miss_same += 1
            if self.miss_same >= 2 and self.mode == "scrcpy" and not self.dead:
                # cỡ đo lại vẫn thế mà scrcpy vẫn bỏ chạm → scrcpy trong máy còn nhớ cỡ CŨ (máy đổi độ phân giải lúc đang mở) → nối lại scrcpy
                self.miss_same = 0
                log(f"  [điều khiển {self.serial}] scrcpy vẫn bỏ cú chạm với cỡ {n} → nối lại scrcpy (tạm chạm bằng lệnh input)")
                self._cleanup(keep_queue=True); self.mode = "input"; self._kick_retry()
        if time.time() - self.miss_log > 60:
            self.miss_log = time.time()
            log(f"  [điều khiển {self.serial}] scrcpy bỏ {self.n_miss} cú chạm (sai cỡ màn hình) → đo lại: {old} → {self.nat}")
            self.n_miss = 0

    def _reader(self, s):
        def rd(n):
            b = b""
            while len(b) < n:
                try: x = s.recv(n - len(b))
                except socket.timeout: continue
                if not x: raise EOFError
                b += x
            return b
        try:
            while not self.dead:
                t = rd(1)[0]
                if t == 0:                       # máy vừa copy chữ → gửi về app
                    n = struct.unpack(">I", rd(4))[0]; txt = rd(n).decode("utf-8", "replace")
                    try: self.on_clip(txt)
                    except Exception: pass
                elif t == 1: rd(8)               # xác nhận đã đặt bộ nhớ copy
                elif t == 2:                     # uhid output
                    rd(2); n = struct.unpack(">H", rd(2))[0]; rd(n)
                else: break
        except Exception:
            pass

    def _cleanup(self, keep_queue=False):
        """Dọn scrcpy-server + adb forward + socket ĐANG có (gọi nhiều lần không sao)."""
        with self.lock:
            s, p, fp = self.sock, self.proc, self.fport
            self.sock = None; self.proc = None; self.fport = None
        try:
            if s: s.close()
        except Exception: pass
        try:
            if p and p.poll() is None: p.kill()
        except Exception: pass
        if fp: threading.Thread(target=adb, args=(self.serial, "forward", "--remove", f"tcp:{fp}"), daemon=True).start()

    def stop(self):
        self.dead = True; self.ready.set()
        try: self.q.put_nowait(None)
        except queue.Full: pass
        self._cleanup()

    # ---------- luồng gửi ----------
    def _writer(self):
        carry = None
        while not self.dead:
            it = carry if carry is not None else self.q.get()
            carry = None
            if it is None or self.dead: break
            self.ready.wait()
            if self.dead: break
            kind, val = it
            if kind == "paste":                              # gom chữ gõ liên tiếp trong 40 ms → 1 lần dán
                text = val; t_end = time.time() + 0.04
                while True:
                    try: nx = self.q.get(timeout=max(0.0, t_end - time.time()))
                    except queue.Empty: break
                    if nx is not None and nx[0] == "paste": text += nx[1]; continue
                    carry = nx; break
                b = text.encode("utf-8")[:200000]; self.seq += 1
                pkg = self._fg_pkg() if (PASTE_TERMUX or PASTE_CV) else ""
                how = paste_how(pkg, self.fg_ic)
                if how == "cav":                                 # 17/11e: Termux bỏ qua phím PASTE → đặt bộ nhớ copy rồi Ctrl+Alt+V (dán của Termux)
                    self._raw(struct.pack(">BqBI", 9, self.seq, 0, len(b)) + b)
                    time.sleep(0.12)
                    self._raw(self._cav_pkt(0) + self._cav_pkt(1))
                    if self.serial not in _CAV_SAID:
                        _CAV_SAID.add(self.serial); log(f"  [điều khiển {self.serial}] dán vào {pkg} bằng Ctrl+Alt+V (app này bỏ qua phím PASTE)")
                elif how == "cv":                                # 12/12f · #119: Chrome / WebView / Firefox bỏ qua phím PASTE → bộ nhớ copy + Ctrl+V
                    self._raw(struct.pack(">BqBI", 9, self.seq, 0, len(b)) + b)
                    time.sleep(0.12)                             # chờ trình duyệt nhận tin "bộ nhớ copy đổi" (không thì dán chữ cũ / rỗng)
                    self._raw(self._cv_pkt(0) + self._cv_pkt(1))
                    if self.serial not in _CV_SAID:
                        _CV_SAID.add(self.serial); log(f"  [điều khiển {self.serial}] dán chữ có dấu vào {pkg or 'trình duyệt'} bằng Ctrl+V (trình duyệt bỏ qua phím PASTE)")
                else:
                    self._raw(struct.pack(">BqBI", 9, self.seq, 1, len(b)) + b)
                time.sleep(0.15)                             # chờ app trong máy dán xong (dán là bất đồng bộ) rồi mới gửi lệnh sau
            elif kind == "raw":
                self._raw(val)
            elif kind == "touch":                            # 12/12j · #127: lệnh chạm — giãn nhịp lệnh "kéo" tới dồn cục
                b, act, ptr, t_in = val
                if act == 2 and TOUCH_PACE > 0:
                    wt = self._pace_wait(ptr, t_in)
                    if wt > 0.0005: time.sleep(wt); self.n_pace += 1
                elif act == 0: self.tw[ptr] = collections.deque([t_in], maxlen=64)      # nhịp đo từ lúc đặt ngón
                self._raw(b)
                if act == 1: self.lw.pop(ptr, None); self.tw.pop(ptr, None)
                else: self.lw[ptr] = time.perf_counter()      # perf_counter: monotonic của Python 3.12 trên Windows chỉ chia 15,6 ms
            elif kind == "shell":
                cmd, t0 = val if isinstance(val, tuple) else (val, 0.0)
                if t0 and cmd.startswith("input ") and time.time() - t0 > 4: continue      # chạm đã cũ (adb kẹt) → bỏ, khỏi bấm nhầm muộn
                adb(self.serial, "shell", cmd, timeout=8 if cmd.startswith("input ") else 15)

    # ---------- 17/11e: dán vào app dòng lệnh (Termux) ----------
    def _fg_pkg(self):
        """Gói app đang hiện trên màn máy ('' = không đọc được). Nhớ 2 giây (dán liên tiếp khỏi hỏi lại). Chỉ gọi từ luồng gửi."""
        now = time.time()
        if now - self.fg_t < 2.0: return self.fg
        pkg, ic = "", ""
        try:
            cmd = "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'"
            if PASTE_CV: cmd += "; dumpsys input_method | grep -E 'mServedInputConnection(Wrapper)?='"     # 12/12f · #119: ô nhận chữ là trang web?
            rc, out, _ = adb(self.serial, "shell", cmd, timeout=4)
            if rc == 0:
                for ln in (out or "").splitlines():
                    m = _IC_RE.search(ln)
                    if m: ic = m.group(1).strip()[:300]; break
                for key in ("mCurrentFocus", "mFocusedApp"):          # cửa sổ đang nhận phím trước; popup / bàn phím → app đang mở
                    for ln in (out or "").splitlines():
                        if key in ln:
                            m = _FG_RE.search(ln)
                            if m: pkg = m.group(1); break
                    if pkg: break
        except Exception:
            pkg, ic = "", ""
        self.fg, self.fg_ic, self.fg_t = pkg, ic, time.time()
        return pkg

    @staticmethod
    def _cav_app(pkg):
        """App dán bằng Ctrl+Alt+V (Termux + bản Termux khác tên gói con) thay cho phím PASTE."""
        return any(pkg == p or pkg.startswith(p + ".") for p in PASTE_CAV_PKGS)

    @staticmethod
    def _cv_pkt(action):
        # phím V (50) kèm Ctrl trái: META_CTRL_ON | META_CTRL_LEFT_ON — phím tắt dán của Chrome / WebView / Firefox (và cả EditText)
        return struct.pack(">BBiii", 0, action, 50, 0, 0x1000 | 0x2000)

    @staticmethod
    def _cav_pkt(action):
        # phím V (50) kèm Ctrl + Alt bên trái: META_CTRL_ON | META_CTRL_LEFT_ON | META_ALT_ON | META_ALT_LEFT_ON
        return struct.pack(">BBiii", 0, action, 50, 0, 0x1000 | 0x2000 | 0x02 | 0x10)

    def _raw(self, b):
        s = self.sock
        if not s or self.mode != "scrcpy": return
        try: s.sendall(b)
        except OSError:
            log(f"  [điều khiển {self.serial}] mất kết nối scrcpy → tạm dùng lệnh input, đang nối lại scrcpy…")
            self._cleanup(keep_queue=True); self.mode = "input"; self._kick_retry()

    def _put(self, kind, val):
        try: self.q.put_nowait((kind, val))
        except queue.Full: pass

    def _send(self, b):
        if self.mode in ("scrcpy",) or not self.ready.is_set(): self._put("raw", b)

    def _send_t(self, b, action, pointer):
        """12/12j · #127: lệnh chạm (đặt / kéo / nhấc) kèm giờ tới máy chủ → luồng gửi giãn nhịp lệnh "kéo" tới dồn cục."""
        if self.mode in ("scrcpy",) or not self.ready.is_set(): self._put("touch", (b, action, pointer, time.perf_counter()))

    def _pace_wait(self, ptr, t_in):
        """(luồng gửi) 12/12j · #127: số giây phải chờ trước khi gửi lệnh "kéo" của ngón ptr (tới máy chủ lúc t_in) để cách lệnh trước của
           ngón đó ≈ nhịp gửi thật của máy khách (trung bình 0,2 giây gần nhất, tính cả lúc đặt ngón · 4–14 ms). Lệnh tới đều → 0. Chờ tối đa TOUCH_PACE kể từ lúc tới."""
        w = self.tw.get(ptr)
        if w is None: w = self.tw[ptr] = collections.deque(maxlen=64)
        w.append(t_in)
        while len(w) > 2 and t_in - w[0] > 0.2: w.popleft()
        if len(w) >= 3 and w[-1] - w[0] >= 0.05: self.tiv = min(0.05, (w[-1] - w[0]) / (len(w) - 1))   # đủ 50 ms mới tin (1 cục dồn ≠ nhịp thật)
        last = self.lw.get(ptr)
        if last is None: return 0.0
        gap = min(0.014, max(0.004, self.tiv * 0.85))
        now = time.perf_counter()
        return max(0.0, min(last + gap - now, t_in + TOUCH_PACE - now))

    def _shell(self, c): self._put("shell", (c, time.time()))

    # ---------- toạ độ ----------
    def set_view(self, vw, vh):
        if vw and vh and self.vw and self.vh and (vw > vh) != (self.vw > self.vh):
            self.miss_same = 0; self.rot_t = 0.0                      # 12/12j · #127: máy vừa xoay xong → đếm lại từ đầu (không hạ cấp oan)
        self.vw, self.vh = vw, vh

    def screen(self):
        """Kích thước màn hình máy theo hướng HIỆN TẠI (đoán hướng theo tỉ lệ hình đang quay) — scrcpy đòi đúng số này."""
        vw, vh = self.vw or 720, self.vh or 1280
        if not self.nat and time.time() - self.nat_t > 3 and not SELFTEST:
            self.nat_t = time.time(); threading.Thread(target=self._nat_bg, daemon=True).start()
        w, h = self.nat if self.nat and min(self.nat) > 0 else (vw, vh)
        if (vw > vh) != (w > h): w, h = h, w
        return w & ~7, h & ~7

    # ---------- app mở nhầm lên màn ảo → đưa về màn chính ----------
    def _dfix_run(self, delay=0.0):
        try:
            if delay: time.sleep(delay)
            if self.dead: return
            self.dfix_at = time.time()
            for pkg, disp in fix_displays(self.serial):
                log(f"  [điều khiển {self.serial}] app {pkg} mở nhầm trên màn ảo #{disp} → đã đưa về màn chính")
        finally:
            self.dfix_busy = False

    def _dfix_soon(self):
        """Sau cú bấm: 1,2 giây sau xem app vừa mở có nằm nhầm màn ảo không (tối đa 1 lần / 2 giây)."""
        if not DISPLAY_FIX or not self.dfix or SELFTEST or self.dead or self.dfix_busy or time.time() - self.dfix_at < 2: return
        self.dfix_busy = True
        threading.Thread(target=self._dfix_run, args=(1.2,), daemon=True).start()

    def _dfix_loop(self):
        time.sleep(3)
        while not self.dead:
            if not self.dfix_busy and time.time() - self.dfix_at >= 14:
                self.dfix_busy = True; self._dfix_run()
            time.sleep(15)

    def _nat_bg(self):
        """Hỏi cỡ màn hình máy ở luồng nền (adb chậm / chập chờn không làm đứng phiên xem)."""
        try:
            n = device_size(self.serial)
            if n: self.nat = n
        except Exception: pass

    def _xy(self, nx, ny):
        w, h = self.screen()
        return min(w - 1, max(0, int(nx * w / 65536))), min(h - 1, max(0, int(ny * h / 65536))), w, h

    # ---------- lệnh ----------
    def touch(self, action, pointer, nx, ny):
        x, y, w, h = self._xy(nx, ny)
        if action == 3: action = 1
        if action == 1: self._dfix_soon()
        if self.mode == "input":
            if action == 0: self.down[pointer] = (x, y, time.time())
            elif action == 1 and pointer in self.down:
                x0, y0, t0 = self.down.pop(pointer)
                dur = int((time.time() - t0) * 1000)
                still = abs(x - x0) + abs(y - y0) < TAP_SLOP
                self._count(still, dur / 1000.0)
                if still and dur < 400 + TAP_HOLD * 1000: self._shell(f"input tap {x} {y}")      # nhả tay tới trễ vì mạng → vẫn là bấm
                else: self._shell(f"input swipe {x0} {y0} {x} {y} {max(80, min(dur, 1500))}")
            return
        if action == 0: self.dpos[pointer] = (x, y, time.monotonic())
        elif action == 1:
            d = self.dpos.pop(pointer, None)
            if d: self._count(abs(x - d[0]) + abs(y - d[1]) <= TAP_SLOP, time.monotonic() - d[2])
        pkt = self._pkt(action, pointer, x, y, w, h)
        if not TAP_HOLD:
            self._send_t(pkt, action, pointer); return
        with self.tlock:
            hd = self.held.get(pointer)
            if action == 0:
                if hd: self.held.pop(pointer, None); self.active.add(pointer); self._send(hd["pkt"])
                if self.held or self.active:                 # đang có ngón khác (đa điểm, chơi game) → gửi ngay, không giữ
                    self._flush_held()
                    self.active.add(pointer); self._send(pkt); return
                self.hgen += 1; g = self.hgen
                self.held[pointer] = {"pkt": pkt, "x": x, "y": y, "g": g, "t": time.monotonic()}
                t = threading.Timer(TAP_HOLD, self._hold_due, args=(pointer, g)); t.daemon = True; t.start()
                return
            if hd:
                moved = abs(x - hd["x"]) + abs(y - hd["y"]) > TAP_SLOP
                if action == 2:
                    if not moved: return                     # nhích nhẹ lúc bấm → bỏ qua, vẫn là "bấm"
                    self.held.pop(pointer, None); self.active.add(pointer)
                    self._send(hd["pkt"] + pkt); return      # bắt đầu kéo → gửi "đặt ngón" + "kéo" ngay
                self.held.pop(pointer, None)                 # NHẤC NGÓN khi "đặt ngón" còn đang giữ → gửi liền nhau = 1 cú bấm
                if moved: self._send(hd["pkt"] + self._pkt(2, pointer, x, y, w, h) + pkt)      # vuốt nhanh không kịp có lệnh kéo
                else: self._send(hd["pkt"] + self._pkt(1, pointer, hd["x"], hd["y"], w, h))   # nhả đúng chỗ bấm
                return
            if action == 1:
                self.active.discard(pointer)
            self._send(pkt)

    @staticmethod
    def _pkt(action, pointer, x, y, w, h):
        return struct.pack(">BBqiiHHHii", 2, action, pointer, x, y, w, h, 0 if action == 1 else 0xFFFF, 0, 0)

    def _flush_held(self):
        """(đang giữ self.tlock) gửi ngay mọi "đặt ngón" còn giữ — đúng thứ tự trước lệnh mới."""
        for p, hd in list(self.held.items()):
            self.held.pop(p, None); self.active.add(p); self._send(hd["pkt"])

    def _hold_due(self, pointer, g):
        """Giữ yên quá TAP_HOLD mà chưa nhấc → khách đang BẤM GIỮ thật → gửi "đặt ngón"."""
        with self.tlock:
            hd = self.held.get(pointer)
            if not hd or hd["g"] != g or self.dead: return
            self.held.pop(pointer, None); self.active.add(pointer); self._send(hd["pkt"])

    def _count(self, still, gap):
        """Đếm cú bấm + số lần "nhả tay" tới máy chủ trễ (mạng khách giật) → 5 phút ghi nhật ký 1 lần nếu có."""
        if not still: return
        self.n_tap += 1
        if gap >= LATE_UP: self.n_late += 1
        if time.time() - self.stat_t >= 300:
            if self.n_pace:
                log(f"  [điều khiển {self.serial}] 5 phút qua: giãn nhịp {self.n_pace} lệnh kéo tới dồn cục (mạng khách giật · nhịp máy khách "
                    f"≈ {self.tiv * 1000:.0f} ms) — giữ đà vuốt")
                self.n_pace = 0
            if self.n_late:
                log(f"  [điều khiển {self.serial}] 5 phút qua: {self.n_tap} cú bấm, {self.n_late} lần lệnh nhả tay tới máy chủ trễ ≥ {LATE_UP:.2f} giây "
                    f"(mạng khách giật) · {f'giữ cú bấm {int(TAP_HOLD * 1000)} ms' if TAP_HOLD else 'không giữ cú bấm'}")
            self.n_tap = self.n_late = 0; self.stat_t = time.time()

    def scroll(self, nx, ny, hv, vv):
        x, y, w, h = self._xy(nx, ny)
        if self.held:
            with self.tlock: self._flush_held()
        f = lambda v: max(-0x8000, min(0x7FFF, int(max(-1.0, min(1.0, v / 120.0)) * 0x8000)))
        if self.mode == "input":
            if vv: self._shell(f"input swipe {x} {y} {x} {max(0, min(h - 1, y + (300 if vv > 0 else -300)))} 120")
            return
        self._send(struct.pack(">BiiHHhhi", 3, x, y, w, h, f(hv), f(vv), 0))

    def key(self, action, code, meta=0):
        if self.mode == "input":
            if action == 0: self._shell(f"input keyevent {int(code)}")
            return
        self._send(struct.pack(">BBiii", 0, action, int(code), 0, int(meta)))

    def press(self, code):
        if self.mode == "input": self._shell(f"input keyevent {int(code)}"); return
        self.key(0, code); self.key(1, code)

    def text(self, s):
        if not s: return
        if self.mode != "input" and any(ord(ch) > 126 or (ord(ch) < 32 and ch not in "\n\t") for ch in s):
            self._put("paste", s); return                   # chữ có dấu (tiếng Việt…): scrcpy không gõ được → dán qua bộ nhớ copy
        if self.mode == "input":                            # 05/12: chế độ dự phòng (adb input) — xem input_text_cmd
            c = input_text_cmd(s)
            if c: self._shell(c)
            return
        b = s.encode("utf-8")
        while b:
            cut = min(len(b), 300)
            part, b = b[:cut], b[cut:]
            self._send(struct.pack(">BI", 1, len(part)) + part)

    def get_clip(self):
        """05/12: khách bấm "Copy từ máy" (web / iPhone) → máy bấm phím COPY (chép chữ đang bôi đen).
           scrcpy đang bật clipboard_autosync → chữ mới tự gửi về khách qua S_CLIP. Chế độ dự phòng adb: không đọc được bộ nhớ copy."""
        if self.mode == "input": return
        self._send(bytes([8, 1]))                    # TYPE_GET_CLIPBOARD, copy_key = COPY

    def clip_set(self, s, paste):
        if self.mode == "input": self.text(s); return
        if paste: self._put("paste", s); return
        b = s.encode("utf-8")[:200000]; self.seq += 1
        self._send(struct.pack(">BqBI", 9, self.seq, 0, len(b)) + b)

    def rotate(self, to=None):
        """Xoay màn máy: to = "land" (ngang) | "port" (dọc); không ghi → đổi sang hướng kia của hình đang phát.
           Khoá hướng bằng cài đặt Android (tắt tự xoay + user_rotation). Lệnh xoay của scrcpy chỉ đổi rồi TRẢ LẠI hướng cũ
           khi máy đang bật tự xoay → khách bấm "Xoay" mà máy đứng im."""
        if to not in ("land", "port"): to = "port" if (self.vw or 0) > (self.vh or 0) else "land"
        r = 1 if to == "land" else 0
        self._shell(f"settings put system accelerometer_rotation 0; settings put system user_rotation {r}; wm user-rotation lock {r} >/dev/null 2>&1")

    def notif(self):
        if self.mode != "input": self._send(bytes([5]))
        else: self._shell("cmd statusbar expand-notifications")


# ================================================================ Đường truyền: TLS trực tiếp / WebSocket
def _small_buffers(writer):
    """Bộ đệm gửi NHỎ: mạng khách chậm → lộ ra ngay ở máy chủ để BỎ KHUNG, thay vì dồn hàng giây hình cũ trong bộ đệm (trễ dần)."""
    try: writer.transport.set_write_buffer_limits(high=64 * 1024, low=16 * 1024)
    except Exception: pass
    try:
        s = writer.get_extra_info("socket")
        if s is not None:
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 128 * 1024)
    except Exception: pass


class Link:
    kind = "?"
    closed = False
    welcomed = False                   # đã gửi WELCOME (hello_keepalive thôi gửi PONG giữ chỗ)
    async def recv(self): raise NotImplementedError
    def write(self, t, payload=b""): raise NotImplementedError

    def dead(self):
        """App / trình duyệt đã ngắt (kết nối đang đóng) — 13/11d: thôi ghi ngay, kết thúc phiên."""
        if self.closed: return True
        try: return bool(self.w.is_closing())
        except AttributeError: return False                 # kiểu kết nối không có is_closing → coi như còn sống (như trước 13/11d)
        except Exception: return True

    async def send(self, t, payload=b"", timeout=5.0):
        """Gửi + chờ mạng nhận bớt (tối đa `timeout` giây — app treo/không đọc → báo lỗi để đóng phiên)."""
        if self.dead(): raise ConnectionResetError("app đã ngắt kết nối")
        self.write(t, payload)
        await asyncio.wait_for(self.w.drain(), timeout)

    def send_nowait(self, t, payload=b""):
        """Gói nhỏ (PONG, STATS, chữ copy…): ghi luôn, KHÔNG chờ — không để hình đang nghẽn làm chậm lệnh khác."""
        if self.dead(): return
        try: self.write(t, payload)
        except Exception: pass

    async def close(self):
        if self.closed: return
        self.closed = True
        try: self.w.close()
        except Exception: pass


class DirectLink(Link):
    kind = "direct"
    def __init__(self, reader, writer, pre=b""):
        self.r, self.w, self.pre = reader, writer, pre                 # pre: 4 byte đầu đã đọc để phân biệt app ↔ công cụ (HTTP)
        _small_buffers(writer)

    async def _read(self, n):
        if self.pre:
            b, self.pre = self.pre[:n], self.pre[n:]
            return b + (await self.r.readexactly(n - len(b)) if len(b) < n else b"")
        return await self.r.readexactly(n)

    async def recv(self):
        n = struct.unpack(">I", await self._read(4))[0]
        if n < 1 or n > 8 * 1024 * 1024: raise ValueError("bad frame")
        b = await self._read(n)
        return b[0], b[1:]

    def write(self, t, payload=b""):
        if len(payload) < 4096: self.w.write(struct.pack(">IB", 1 + len(payload), t) + payload)
        else: self.w.write(struct.pack(">IB", 1 + len(payload), t)); self.w.write(payload)


WS_GUID = "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"

# ---- Đẩy app cũ từ Cloudflare về đường thẳng ----
# App (Android ≤ 1.48, PC ≤ 1.102) nhớ đường nối được lần trước và thử nó ĐẦU TIÊN: đã từng đi Cloudflare (lúc modem chưa mở cổng)
# thì mở cổng rồi vẫn đi Cloudflare mãi (trễ ~100 ms, giật). Khi đã có máy ở NGOÀI mạng nhà nối thẳng được vào cổng phát hình
# (= modem đã mở cổng), lần đầu mỗi IP vào bằng WebSocket sẽ nhận 503 trong 20 giây → app tự thử đường thẳng và nhớ nó.
# Sau đó IP đó đi WebSocket bình thường 6 giờ (máy không nối thẳng được chỉ chậm ~20 giây, 6 giờ 1 lần).
# Chỉ đẩy app CloudBlue (User-Agent BlueRobloxApp/ · BlueRobloxPC/) — trình duyệt (play.html) không có đường thẳng, không đụng.
# Tắt: WS_NUDGE=0 trong cloudphone.conf.
WS_NUDGE = str(C.get("WS_NUDGE", "1")).strip() != "0"
NUDGE_WIN, NUDGE_COOL, NUDGE_PROOF = 20, 6 * 3600, 24 * 3600
_DIRECT_OK_F = os.path.join(RTC, "direct-ok.txt")          # giữ mốc qua khởi động lại (đường thẳng web chỉ báo khi cổng đã mở)
try: _direct_ok_t = float(open(_DIRECT_OK_F).read().strip() or 0)   # lúc gần nhất có máy ở ngoài mạng nhà nối được vào cổng phát hình
except (OSError, ValueError): _direct_ok_t = 0.0
_nudge = {}                         # IP khách → (hết trả 503 lúc, hết miễn lúc)


def _global_ip(host):
    try:
        import ipaddress
        ip = ipaddress.ip_address(str(host).split("%")[0])
        if getattr(ip, "ipv4_mapped", None): ip = ip.ipv4_mapped
        return ip.is_global
    except ValueError:
        return False


# 03/12m · SỔ ĐƯỜNG NỐI — khách và máy PC cho thuê (VPS ảo hoá / VPS GPU) đang vào trạm này bằng ĐƯỜNG NÀO:
#   lan = trong mạng nhà · pub = IP công khai (cổng modem) · vps = VPS trung chuyển trong nước (frpc đưa vào từ 127.0.0.1) · cf = vòng Cloudflare.
# Ghi logs/routes.json mỗi phút → cloudphoned gửi web → thẻ máy chủ (admin) hiện. Chỉ ĐẾM — không đổi cách nối / cách phát hình.
ROUTES_F = os.path.join(B, "logs", "routes.json")
NOTICE_F = os.path.join(B, "redroid", "notices.json")
ROUTE_KEEP_S = 7200
_ROUTES = collections.deque(maxlen=6000)                      # (lúc, "v" khách mở máy, đường)
_VT = collections.deque(maxlen=6000)                          # 10/12aa: (lúc, khoá kiểm chứng đường hình: turn/frp/direct/udp/fall/cut/cong/kdl)
_OS = collections.deque(maxlen=6000)                          # 17/12a · #205: (lúc, os khách gửi trong HELLO)


def os_norm(val):
    """Chuẩn hoá chuỗi os trong HELLO (≤ 24 ký tự; thiếu → '?')."""
    s = re.sub(r"[^A-Za-z0-9._ /-]", "", str(val or "").strip())[:24].strip()
    return s or "?"


def os_note(val, now=None):
    """Ghi 1 lượt mở phiên theo os vào sổ _OS (không bao giờ ném lỗi)."""
    try:
        _OS.append((now or time.time(), os_norm(val)))
    except Exception:
        pass


def notice_for(name):
    """Đọc thông báo VRAM / hệ thống đang có hiệu lực cho máy tên name (redroid/notices.json)."""
    try:
        with open(NOTICE_F, encoding="utf-8") as fh:
            d = json.load(fh)
        rec = d.get(name) if isinstance(d, dict) else None
        if isinstance(rec, dict) and rec.get("msg"):
            t = float(rec.get("t") or 0); ttl = float(rec.get("ttl") or 360)
            if 0 <= time.time() - t < ttl:
                return str(rec["msg"])[:400]
    except Exception:
        pass
    return ""


def vt_note(k, now=None):
    """10/12aa: ghi 1 sự kiện đường hình UDP vào sổ kiểm chứng (_VT). KHÔNG bao giờ ném lỗi."""
    try:
        if k: _VT.append((now or time.time(), str(k)))
    except Exception:
        pass


def link_route(link):
    """Kết nối này vào trạm bằng đường nào → "lan" · "pub" · "vps" · "cf" · "" (không rõ)."""
    k = getattr(link, "kind", "")
    if k == "ws": return "cf"
    if getattr(link, "via_relay", False): return "vps"
    try: host = (link.w.get_extra_info("peername") or ("",))[0]
    except Exception: host = ""
    try:
        import ipaddress
        ip = ipaddress.ip_address(str(host).split("%")[0])
        if getattr(ip, "ipv4_mapped", None): ip = ip.ipv4_mapped
    except ValueError:
        return ""
    if ip.is_loopback: return "vps"                           # frpc của máy này đưa kết nối từ VPS vào
    return "pub" if ip.is_global else "lan"


def route_note(kind, link, now=None):
    """Ghi 1 lượt mở máy (kind "v") theo đường của kết nối; trả tên đường. KHÔNG bao giờ ném lỗi (đang nằm trên đường mở máy của khách)."""
    try:
        r = link_route(link)
        if r: _ROUTES.append((now or time.time(), kind, r))
        return r
    except Exception:
        return ""


def route_state(now=None):
    """{t, v: khách ĐANG xem theo đường, v2h: lượt mở 2 giờ qua, pc: máy PC đang nối vào trạm theo đường, vt/vt2h: đường hình UDP/TCP, dok: lần gần nhất có máy ngoài mạng nối thẳng}."""
    now = now or time.time(); out = {"t": int(now)}
    live = collections.Counter()
    vt = collections.Counter()
    os_live = collections.Counter()
    lag_n = lag_slow = 0
    try:
        for x in list(SESSIONS.values()):
            if not getattr(x, "closed", False):
                live[link_route(x.link) or "?"] += 1
                if hasattr(x, "os"):
                    os_live[getattr(x, "os", "?") or "?"] += 1
                if not getattr(x, "is_preview", False):
                    vt[(getattr(x, "rtc_path", "") or "udp") if getattr(x, "rtc_on", False)
                       else "park" if getattr(x, "kbps_req", 0) else "tcp"] += 1          # 10/12ab: app đậu phiên / ô nhỏ (xin cố định kbps) → "park"
                    if getattr(x, "_lag_active", False):
                        lag_n += 1
                        if getattr(x, "_lag_slow", False): lag_slow += 1
    except Exception: pass
    pc = collections.Counter()
    try:
        if PCRELAY:
            for src in list(PCRELAY.SOURCES.values()):
                if getattr(src, "closed", False): continue
                pc[getattr(src, "route", "") or "?"] += 1
                for v in list(getattr(src, "viewers", ())): live[link_route(v.link) or "?"] += 1
    except Exception: pass
    v2h = collections.Counter(r for t, k, r in list(_ROUTES) if k == "v" and 0 <= now - t <= ROUTE_KEEP_S)
    vt2h = collections.Counter(k for t, k in list(globals().get("_VT", ())) if 0 <= now - t <= ROUTE_KEEP_S)
    os2h = collections.Counter(k for t, k in list(globals().get("_OS", ())) if 0 <= now - t <= ROUTE_KEEP_S)
    if live: out["v"] = dict(live)
    if v2h: out["v2h"] = dict(v2h)
    if pc: out["pc"] = dict(pc)
    if vt: out["vt"] = dict(vt)
    if vt2h: out["vt2h"] = dict(vt2h)
    if os_live: out["os"] = dict(os_live)
    if os2h: out["os2h"] = dict(os2h)
    if lag_n >= 2: out["lag"] = {"n": lag_n, "slow": lag_slow, "pct": round(100.0 * lag_slow / lag_n, 1)}
    if _direct_ok_t > 0: out["dok"] = int(_direct_ok_t)
    try:
        cfb = cf_bw_snapshot(now)
        if cfb: out["cf_bw"] = cfb                                     # 14/12c: lưu lượng 1.1.1.1 (Cloudflare TURN) trong tháng → Admin cộng gộp toàn dàn
    except Exception: pass
    return out


def routes_write(path=None, now=None):
    try:
        path = path or ROUTES_F
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "w", encoding="utf-8") as f: json.dump(route_state(now), f)
        os.replace(path + ".tmp", path)
        return True
    except Exception:
        return False


def note_direct_peer(writer):
    """Có kết nối vào cổng phát hình từ IP công khai → cổng modem chắc chắn đã mở."""
    global _direct_ok_t
    try: host = (writer.get_extra_info("peername") or ("",))[0]
    except Exception: host = ""
    if _global_ip(host):
        save = time.time() - _direct_ok_t > 600
        _direct_ok_t = time.time()
        if save:
            try:
                with open(_DIRECT_OK_F, "w") as fh: fh.write(str(int(_direct_ok_t)))
            except OSError: pass


def ws_should_nudge(hdr, now=None):
    if not WS_NUDGE: return False
    ua = hdr.get("user-agent", "")
    if not (ua.startswith("BlueRobloxApp/") or ua.startswith("BlueRobloxPC/")): return False
    now = time.time() if now is None else now
    if now - _direct_ok_t > NUDGE_PROOF: return False                 # chưa thấy ai ở ngoài nối thẳng được → cổng có thể chưa mở
    ip = (hdr.get("cf-connecting-ip") or "").strip()
    if not ip: return False
    if len(_nudge) > 50000:
        for k in [k for k, v in _nudge.items() if v[1] < now]: _nudge.pop(k, None)
    until, cool = _nudge.get(ip, (0.0, 0.0))
    if now < until: return True
    if now < cool: return False
    _nudge[ip] = (now + NUDGE_WIN, now + NUDGE_COOL)
    return True


# ---- Đo tốc độ đường vòng Cloudflare: GET /v2/speed?kb=N&t=MÃ → N KB dữ liệu ngẫu nhiên (ketnoi.py đo QUIC ↔ HTTP/2) ----
# Chỉ trả khi đúng MÃ (băm từ khoá máy chủ — người ngoài không đoán được), tối đa 8 MB/lần, 1 lần đo một lúc.
SPEED_TOKEN = hashlib.sha256(((KEY or "") + "|" + NODE_ID + "|cb-speed").encode()).hexdigest()[:24]
_SPEED_CHUNK = os.urandom(65536)
_speed_busy = [False]


async def speed_reply(first_line, writer):
    """Dòng đầu yêu cầu HTTP là GET /v2/speed… đúng mã → gửi dữ liệu đo rồi đóng, trả True. Không phải → False (xử lý như cũ)."""
    try: path = first_line.split(" ")[1]
    except IndexError: return False
    if not path.startswith("/v2/speed"): return False
    q = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query)
    if not hmac_eq((q.get("t") or [""])[0], SPEED_TOKEN) or _speed_busy[0]:
        writer.write(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); await writer.drain(); writer.close(); return True
    try: n = max(1, min(8192, int((q.get("kb") or ["64"])[0]))) * 1024
    except ValueError: n = 65536
    _speed_busy[0] = True
    try:
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/octet-stream\r\nCache-Control: no-store, no-transform\r\n"
                     b"Content-Length: %d\r\nConnection: close\r\n\r\n" % n)
        sent = 0
        while sent < n:
            part = _SPEED_CHUNK[:min(len(_SPEED_CHUNK), n - sent)]
            writer.write(part); sent += len(part)
            await asyncio.wait_for(writer.drain(), 30)
    except Exception:
        pass
    finally:
        _speed_busy[0] = False
        try: writer.close()
        except Exception: pass
    return True


def hmac_eq(a, b):
    import hmac
    return hmac.compare_digest(str(a).encode(), str(b).encode())


class WSLink(Link):
    kind = "ws"
    def __init__(self, reader, writer):
        self.r, self.w = reader, writer; self.frag = None; self.op = 0
        _small_buffers(writer)

    @staticmethod
    async def accept(reader, writer, first=b"", direct=False):
        """direct=True: TRÌNH DUYỆT nối thẳng vào cổng TLS của app (wss://dN.<miền>:PORT/v2/stream) — first = dòng đầu đã đọc."""
        head = first + await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), 10)
        lines = head.decode("latin-1").split("\r\n")
        hdr = {}
        for ln in lines[1:]:
            if ":" in ln: k, v = ln.split(":", 1); hdr[k.strip().lower()] = v.strip()
        if hdr.get("upgrade", "").lower() != "websocket" or "sec-websocket-key" not in hdr:
            if await speed_reply(lines[0], writer): return None
            body = b"BlueRoblox stream v2"
            writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: text/plain\r\nContent-Length: %d\r\nConnection: close\r\n\r\n%s" % (len(body), body))
            await writer.drain(); writer.close(); return None
        req_host = (hdr.get("host") or "").split(":", 1)[0].strip().lower()
        via_relay = bool(RELAY_HOST and req_host == RELAY_HOST)
        if not direct and not via_relay and ws_should_nudge(hdr):    # app cũ đang dính Cloudflare → bảo nó thử đường thẳng
            writer.write(b"HTTP/1.1 503 Service Unavailable\r\nRetry-After: 2\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
            await writer.drain(); writer.close(); return None
        acc = base64.b64encode(hashlib.sha1((hdr["sec-websocket-key"] + WS_GUID).encode()).digest()).decode()
        writer.write(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                      f"Sec-WebSocket-Accept: {acc}\r\n\r\n").encode())
        await writer.drain()
        lk = WSLink(reader, writer)
        lk.via_relay = via_relay                                   # 03/12m: sổ đường nối (link_route) phân biệt VPS trung chuyển ↔ nối thẳng
        if direct or via_relay: lk.kind = "wsd"                    # web đi THẲNG hoặc VPS VN: ngưỡng chậm / bitrate như app đi thẳng
        if not direct:
            xff = (hdr.get("x-forwarded-for") or "").split(",", 1)[0].strip()
            lk.ip = ((hdr.get("cf-connecting-ip") or xff).strip())[:45]   # 21/11a + 29/11a: IP khách (Cloudflare hoặc Caddy VPS VN)
        return lk

    async def _frame(self):
        b0, b1 = await self.r.readexactly(2)
        fin, op, masked, n = b0 & 0x80, b0 & 0x0F, b1 & 0x80, b1 & 0x7F
        if n == 126: n = struct.unpack(">H", await self.r.readexactly(2))[0]
        elif n == 127: n = struct.unpack(">Q", await self.r.readexactly(8))[0]
        if n > 8 * 1024 * 1024: raise ValueError("ws frame too big")
        mk = await self.r.readexactly(4) if masked else None
        data = await self.r.readexactly(n) if n else b""
        if mk and n:
            m = (mk * (n // 4 + 1))[:n]
            data = (int.from_bytes(data, "little") ^ int.from_bytes(m, "little")).to_bytes(n, "little")
        return fin, op, data

    async def recv(self):
        while True:
            fin, op, data = await self._frame()
            if op == 8: raise EOFError("ws close")
            if op == 9: self._wframe(10, data); continue
            if op == 10: continue
            if op in (1, 2):
                if fin:
                    if op == 2 and data: return data[0], data[1:]
                    continue
                self.frag, self.op = bytearray(data), op; continue
            if op == 0 and self.frag is not None:
                self.frag += data
                if fin:
                    d, o = bytes(self.frag), self.op; self.frag = None
                    if o == 2 and d: return d[0], d[1:]

    def _wframe(self, op, data):
        n = len(data)
        hdr = bytes([0x80 | op]) + (bytes([n]) if n < 126 else (b"\x7e" + struct.pack(">H", n)) if n < 65536 else (b"\x7f" + struct.pack(">Q", n)))
        self.w.write(hdr)
        if n: self.w.write(data)

    def write(self, t, payload=b""):
        if len(payload) < 4096: self._wframe(2, bytes([t]) + payload)
        else:                                               # khung lớn: ghi đầu khung + dữ liệu riêng (không chép cả khung hình)
            n = 1 + len(payload)
            hdr = b"\x82" + ((b"\x7e" + struct.pack(">H", n)) if n < 65536 else (b"\x7f" + struct.pack(">Q", n)))
            self.w.write(hdr + bytes([t])); self.w.write(payload)

    async def close(self):
        if self.closed: return
        try: self.w.write(b"\x88\x00")
        except Exception: pass
        await Link.close(self)


# ================================================================ 06/12a: ĐƯỜNG UDP (WebRTC) cho web — cbrtc.exe (Go · pion) chạy kèm
# GenPlay (máy thật, WebRTC) mượt trên 4G vì hình đi RTP/UDP: mất gói chỉ xin lại đúng gói đó (NACK), không đứng cả dòng như TCP; ước lượng
# băng thông GCC theo độ trễ từng gói → tự hạ TRƯỚC khi nghẽn. Ở đây bluestream giữ nguyên bộ nén (scrcpy / cbvideo / ffmpeg), chỉ đưa nguyên
# khung H.264 sang cbrtc (nội bộ 127.0.0.1) → cbrtc đóng gói RTP gửi UDP thẳng cho trình duyệt (P2P, không qua Cloudflare). Báo hiệu
# (offer / answer) đi trên đường nối đã xác thực (C_RTC / S_RTC) → chỉ khách đang xem máy mới mở được. Chạm / phím đi DataChannel "in".
# Web không thấy hình UDP (mạng chặn UDP…) → tự về TCP như cũ. Tắt: STREAM_RTC=0 trong cloudphone.conf.
# Cổng UDP: STREAM_RTC_PORT (mặc định = STREAM_PORT; TCP và UDP cùng số không đụng nhau) — UPnP tự mở thêm cổng UDP này trên modem.
RTC_EXE = os.path.join(B, "cbrtc.exe")
RTC_FILE = ("cbrtc.exe", "5769ea80ca102a80320a9e366b1310bc")          # md5 ghim (nguồn windows/cbrtc/, Go + pion · 14/12c: sửa lỗi timer Windows gây tràn hàng đệm ss.q + rải khung khoá 28 ms / 55 Mbps + báo dbytes/turn_src đếm băng thông 1.1.1.1 · 14/12b: rải khung khoá I-frame êm + diệt vòng xoáy congPLI · 14/12a: Multi-TURN / TURNS TLS 5349-443 / Cloudflare TURN Anycast + DataChannel in_fast unordered · 13/12b: MTU 1100 an toàn 4G/5G + giãn PLI 800 ms + R_CONG "pli" + TURN VPS riêng 4G/5G · 10/12aa: TURN + R_CONG + path) — file lạ / sai bản không bao giờ chạy
RTC_ON = WIN and str(C.get("STREAM_RTC", "1")).strip().lower() not in ("0", "off", "false", "no")
RTC_UDP_PORT = _int_conf("STREAM_RTC_PORT", PORT)
RTC_AUTO_KBPS = max(1500, _int_conf("STREAM_RTC_AUTO_KBPS", 12000))    # 14/12c: trần của Tự động khi hình đi UDP lên 12 Mbps (nét Full HD / 2K ngay)
RTC_START_KBPS = max(800, _int_conf("STREAM_RTC_START_KBPS", 3000))   # vừa lên UDP mà đang ở mức khởi đầu thấp → tăng 1 lần tới mức này
def rtc_pd(v):
    """06/12k: "min,max" ms (STREAM_RTC_PD) → [min, max] gửi cbrtc (playout-delay: bộ đệm chống giật của trình duyệt / app Android
       ≥ min và ≤ max ms). "off" / sai → None (cbrtc không gắn, như 06/12b). Mặc định 10,35 (4G/5G) · Wi-Fi 0,20 (không đệm)."""
    try:
        a, b = [int(float(x)) for x in str(v).replace(" ", "").split(",")]
    except (TypeError, ValueError):
        return None
    if not (0 <= a <= b <= 1000): return None
    a = max(a, 5); return [a, max(a, b)]                         # 22/12a: KHÔNG BAO GIỜ min 0 (min 0 → libwebrtc vẽ khung ngay khi tới, bỏ nhịp → giật)
def rtc_mob(s):
    """20/12b: khách đang (hoặc CÓ THỂ đang) đi 4G/5G. net "c" = 4G/5G · "w" = Wi-Fi. iPhone / iPad và vài trình duyệt Android KHÔNG báo được loại mạng:
       từ 14/12c bị xếp nhầm vào Wi-Fi → đệm 0–20 ms, nhảy thẳng 8000 kbps, leo 35 % mỗi 2,5 giây trên sóng di động. Máy tính không báo mạng → như Wi-Fi."""
    net = getattr(s, "net", "") or ""
    if net: return net == "c"
    return str(getattr(s, "os", "") or "").strip().lower().startswith(("ios", "ipados", "android"))
RTC_PD = rtc_pd(C.get("STREAM_RTC_PD", "10,100"))                      # 22/12a: 4G/5G 10..100 ms (trần 50 ms quá thấp: khung tới trễ bị vẽ dồn → khựng)
RTC_PD_WIFI = rtc_pd(C.get("STREAM_RTC_PD_WIFI", "10,80"))             # 22/12a: Wi-Fi 10..80 ms (bỏ 0..20: min 0 = vẽ khung ngay khi tới → giật theo mạng; đo 22/12 chỉ 26–33 % khung đúng nhịp)
RTC_ON_BOOST_CELL = max(1500, _int_conf("STREAM_RTC_ON_BOOST_CELL", 3500))  # 20/12b: trả về 14/12b (14/12c nhảy 5000 → tràn hàng chờ trạm ngay giây đầu)
RTC_ON_BOOST_MOB = max(1500, _int_conf("STREAM_RTC_ON_BOOST_MOB", 4500))    # 20/12b: điện thoại không báo loại mạng (iPhone…)
RTC_AUTO_MOB_KBPS = max(1500, _int_conf("STREAM_RTC_AUTO_MOB_KBPS", 8000))  # 20/12b: trần Tự động cho 4G/5G + iPhone (Wi-Fi / máy tính giữ 12000)
# 22/12b · 4G/5G "PING KHÁ CAO" (chủ shop 22/12 19:47, đo S25U 4G + nhật ký win5): khách chọn Nét / Siêu nét / Nét 2K thì trần đường UDP là 10000–12000
#   (máy thật tới 20000) kể cả trên 4G — bộ nén vọt 13–15 Mbps mà trạm 4G chỉ chở ~6–9 Mbps (GCC ước lượng theo trễ 5600–6300) → trễ dồn +100…580 ms,
#   hạ rồi "trả lại 10200" rồi leo lại 12000 (răng cưa mỗi 2–12 phút), có lần mất 70 % gói, đứng hình 3 giây, rơi về TCP. Nay:
#   (1) 4G/5G + điện thoại không báo mạng: trần UDP RTC_CELL_MAX_KBPS ở MỌI mức nét (khách tự đặt kbps thì giữ ý khách);
#   (2) không leo khi trễ dồn ≥ RTC_UP_D_MOB ms hoặc còn mất ≥ 1 % gói (hàng chờ trạm vừa bắt đầu dồn — trước leo tới khi trễ dồn 30 ms);
#   (3) hạ vì nghẽn mà đang gửi thật (≥ 60 % mức) và ước lượng theo trễ thấp hẳn (< 90 %) → nhớ ước lượng đó là sức tải, KHÔNG coi là "sóng sụt
#       thoáng qua" rồi trả lại 85 % mức đang chạy; (4) UDP sập trên 4G/5G (đứng hình → về TCP) → quên mức "trả lại", trần = 0,75 × mức lúc sập,
#       tính là 1 lần hạ (giữ trần thích ứng). Tắt (1): STREAM_RTC_CELL_MAX_KBPS=0.
RTC_CELL_MAX_KBPS = (lambda v: max(1500, v) if v > 0 else 0)(_int_conf("STREAM_RTC_CELL_MAX_KBPS", 8000))
RTC_UP_D_MOB = max(5, _int_conf("STREAM_RTC_UP_D_MOB", 20))
RTC_TS_GRID = str(C.get("STREAM_RTC_TS_GRID", "1")).strip() != "0"       # 22/12b: nhãn thời gian khung đi UDP đều nhịp (TsGrid)
RTC_ON_BOOST_WIFI = max(1500, _int_conf("STREAM_RTC_ON_BOOST_WIFI", 8000))  # 14/12c: vừa vào UDP trên Wi-Fi → nhảy ngay 8000 kbps (nét 2K tức thì)
def rtc_boost_k(s):
    """Mức nhảy ngay khi vừa vào đường UDP (cũng là mức được leo tới khi màn đang đứng yên — 20/12b)."""
    return RTC_ON_BOOST_CELL if getattr(s, "net", "") == "c" else RTC_ON_BOOST_MOB if rtc_mob(s) else RTC_ON_BOOST_WIFI
RTC_PLI_CONG_GAP = max(1.0, float(C.get("STREAM_RTC_PLI_CONG_GAP", "4.0") or 4.0))  # 14/12b: giãn 2 lần hạ vì R_CONG "pli" ≥ 4 giây
RTC_BLOAT_MS = max(40, _int_conf("STREAM_RTC_BLOAT_MS", 100))   # 06/12k: RTT vượt mức thấp nhất 30 giây qua chừng này ms = hàng chờ trạm 4G/5G đang dồn → hạ
RTC_RTT_WIN = 30.0
RTC_SGAP_S = 0.15                                                       # 06/12k: máy chủ ngừng gửi khung lâu hơn chừng này → app / web báo "đứng hình" ≠ mạng
RTC_SGAP_HOLD = 4.5                                                     # … bỏ qua báo đứng hình của app / web trong chừng này giây sau đó
RTC_LOSS_BAD = 0.08                                                     # mất ≥ 8% gói (sau NACK) 3 giây liền → hạ bitrate
# 10/12a · 4G/5G "delay cao" mà Wi-Fi thì không: trước 10/12 cbrtc KHÔNG báo được RTT / mất gói (pion GetStats không có RemoteInboundRTP → rtt
# rỗng, loss = 0) nên luật "trễ dồn" 06/12k và "mất ≥ 8%" chưa từng chạy; cú "tăng ngay" lên 3000 kbps lại tin ước lượng GCC (dao động
# 0,8 → 30 Mbps khi mạng không đổi). Trạm 4G có hàng chờ rất sâu: gửi quá sức trạm thì không mất gói mà hình tới muộn dần — đo Chrome thật +
# mạng giả (trạm 2,5 Mbps, hàng chờ 800 ms): trễ thêm ~1,5 giây, đứng hình 7 giây; Wi-Fi nhà dư băng thông nên không gặp.
# Nay cbrtc 10.12a đọc Receiver Report của khách → mỗi giây có RTT + tỉ lệ mất gói THẬT. Bộ nén đổi bitrate tại chỗ (lệnh B) → bộ điều nhanh:
#   trễ dồn (RTT − thấp nhất RTC_RTT_WIN giây) ≥ RTC_Q_SEV ms hoặc mất ≥ 15% → hạ còn 1/2 ngay · ≥ RTC_Q_MOD ms / mất ≥ 5% / app báo đứng hình
#   2 giây liền → còn 0,7 (kẹp theo GCC, không dưới 0,4) · yên (trễ dồn < 25 ms, mất < 1%) → tăng từng bậc: 4G/5G ×1,15 mỗi 5 giây, còn lại ×1,25
#   mỗi 4 giây; 60 giây sau nghẽn không vượt 0,95 × mức vừa nghẽn. Hạ vì trễ mà 5 giây sau trễ không bớt → ping nền đổi (không phải hàng chờ
#   do mình) → lấy mức mới làm nền. Bộ nén không nhận B / cbrtc cũ → luật cũ. Tắt: STREAM_RTC_FAST=0.
RTC_FAST = str(C.get("STREAM_RTC_FAST", "1")).strip() != "0"
RTC_CONG = str(C.get("STREAM_RTC_CONG", "1")).strip() != "0"            # 10/12aa: nhận báo nghẽn sớm R_CONG (GCC ~100 ms / hàng đệm cbrtc đầy) → hạ ngay bằng lệnh B
# 10/12ac · GIỮ TRẦN THÍCH ỨNG: số đo 2 giờ (routes.vt2h) win61 370 lần "cut", win4 148 mà mỗi máy chủ chỉ vài chục phiên UDP — đường lên nghẽn
#   theo đợt: hạ → 60 giây sau hết chặn trần, tăng ×1,15 / 5 giây → 1–3 phút lại chạm nghẽn (răng cưa, mỗi lần khách khựng / trễ dồn rồi mới hạ).
#   Nay phiên bị hạ ≥ 3 lần trong CEIL_S giây (_rtc_fast "cut" + _rtc_cong "cong") → giữ trần = 0,9 × trung vị các mức lúc hạ, trong
#   60 × 2^(k−2) giây (k=3: 2 phút · 4: 4 · 5: 8 · ≥ 6: 10 phút = RATE_HOLD_MAX); đang giữ mà hạ tiếp → gia hạn. Hết giữ → 5 phút dò chậm
#   (+5% mỗi 20 giây). Phiên ổn (< 3 lần hạ) như cũ. Tắt: STREAM_RTC_HOLD=0.
#   k chỉ đếm lần hạ SAU KHI mức đã tăng lại (răng cưa): 1 cú nghẽn mà _rtc_fast + R_CONG hạ dồn 2–4 lần liền (chưa tăng lại) = 1 lần —
#   mô phỏng: đếm mọi lần hạ thì mạng tụt lẻ mỗi 7–12 phút cũng bị giữ oan (bitrate −15…46%, số lần hạ không giảm).
RTC_HOLD = str(C.get("STREAM_RTC_HOLD", "1")).strip() != "0"
RTC_CONG_GAP = 1.0
RTC_Q_SEV = max(80, _int_conf("STREAM_RTC_Q_SEV", 200))
RTC_Q_MOD = max(30, _int_conf("STREAM_RTC_Q_MOD", 60))
# 20/12b · HẾT BÓP OAN (chủ shop 20/12: "4G/5G đang bị bóp rất nhiều, máy lag"). Nhật ký 17 máy chủ / 24 giờ: 8.203 lần hạ trên 2.929 lượt xem, 34 % thời
#   gian nằm dưới 1000 kbps. 1.634 / 2.598 lần hạ "mất gói" đúng các phân số nhỏ 1/2, 1/3, 1/4…: màn đứng yên chỉ gửi vài gói mỗi giây, rớt 1 gói trong
#   2 gói bị hiểu là "mất 50 %" → cắt đôi; sóng di động rớt lẻ vài % (không phải do mình gửi nhiều) bị cắt mãi tới 180 kbps. Ngược lại màn đứng yên
#   lại được tính là "đường yên" → leo lên 12000 kbps mà chưa hề gửi thử → vào game là tràn hàng chờ trạm (trễ dồn +700 ms) rồi lại cắt đôi.
#   Nay: (1) mất gói tính trên ≥ RTC_EV_PK gói / 3 giây; (2) trễ dồn / đứng hình chỉ tính khi mình đang gửi đáng kể; (3) hạ vì mất gói mà vẫn mất y như cũ
#   và không trễ dồn → rớt do sóng, trả lại mức cũ; (4) chỉ leo khi đang thật sự dùng tới mức hiện tại; (5) nhớ sức tải đo được lúc nghẽn, leo nhanh tới
#   gần mức đó rồi nhích dần. Tắt phần này: STREAM_RTC_EV=0.
RTC_EV = str(C.get("STREAM_RTC_EV", "1")).strip() != "0"
RTC_LOW_K = max(300, _int_conf("STREAM_RTC_LOW_K", 1200))                  # 20/12c: sức tải đo được dưới mức này = sóng vừa sập (thang máy, hầm xe) → không ghìm, thử lại nhanh
RTC_EV_PK = max(10, _int_conf("STREAM_RTC_EV_PK", 40))
RTC_Q_MOD_MOB = max(RTC_Q_MOD, _int_conf("STREAM_RTC_Q_MOD_MOB", 90))     # 4G/5G ping tự nhảy 40–80 ms kể cả khi không gửi gì
# 22/12e · 4G/5G KẸT GIẢI MÃ DO SÓNG (S25U 22/12 21:18–21:19 · LTE SNR −2 dB · ping tới trạm trung chuyển mất 11 %): app báo nhận gói mà không ra
#   khung trong khi hàng chờ trạm KHÔNG dồn (< 40 ms) và RR không mất gói đáng kể = khung lỡ vì sóng chập chờn, không phải nghẽn. Luật cũ coi là nghẽn
#   NẶNG: hạ ½ mỗi lần báo (1 lần kẹt báo 2 giây liền = hạ 2 lần) · 3 giây sau đổi cỡ nhỏ · 3 lần / 10 phút → ghìm trần 120 giây · nhớ mức thấp cho lượt
#   sau (đo: 585 → 292 → 180, ghìm 180 kbps = hình 352x624 · 12 khung/giây; lượt UDP sau bắt đầu 269). Hạ bitrate không cứu được khung đã lỡ — cần khung
#   khoá. Nay: xin khung khoá ngay + hạ nhẹ RTC_RS_CUT (không ghìm trần, không nhớ mức, không đổi cỡ) · báo liền sau ≤ RTC_RS_SAME giây = cùng 1 lần
#   kẹt → không hạ thêm · ≥ RTC_RS_MAX lần kẹt riêng / RTC_RS_WIN giây hoặc kẹt liền > RTC_RS_LONG giây → hạ như cũ. Wi-Fi / máy tính như cũ.
#   Tắt: STREAM_RTC_RS_CUT=0.
RTC_RS_CUT = max(0.0, min(0.5, _float_conf("STREAM_RTC_RS_CUT", 0.2)))
RTC_RS_SAME, RTC_RS_WIN, RTC_RS_MAX, RTC_RS_LONG = 4.0, 30.0, 3, 6.0
def rtc_capk(f, now, cur, sent, est, loss=0.0):
    """20/12b: gọi lúc vừa thấy nghẽn → sức tải của đường (kbps), đồng thời ghi sổ để trả mức lại ngay khi hàng chờ rút (f["back"]).
       own = vừa leo ≤ 7 giây đã nghẽn (do mình leo quá tay) / mức chưa từng chạy yên · okk = mức gần nhất đã chạy yên ≥ 3 giây · fade = đang yên tự nhiên nghẽn (sóng sụt thoáng qua)."""
    if not RTC_EV: return int(cur)
    ok = float(f.get("okk") or 0.0); cuts = [now - x[0] for x in f.get("cuts", ()) if now - x[0] < 20]
    own = not ok or now - float(f.get("up_at") or 0.0) < 7; again = bool(cuts)
    c = cur
    if sent >= cur * 0.4:
        if 0 < est < cur: c = est
        if loss >= 0.1 and min(cuts, default=99) > 6: c = min(c, sent * (1.0 - loss))      # vừa hạ xong thì gói mất là của mức cũ
    c = max(c, cur * 0.35)
    if ok and cur > ok * 1.05: c = max(c, min(ok, cur))                       # mức trước khi leo vẫn chạy yên → về đó
    elif own or again: f["okk"] = 0                                           # mức từng yên mà nay nghẽn lặp lại → bỏ
    elif 0 < est < cur * 0.9 and sent >= cur * 0.6: f["okk"] = 0            # 22/12b: đang gửi thật mà ước lượng thấp hẳn → trạm hết sức, không phải sóng sụt
    else: c = cur                                                             # sóng sụt thoáng qua → nhớ mức đang chạy
    f["rd_on"] = False; f["own"] = own; f["back"] = int(c * 0.85); f["nf"] = min(12, int(f.get("nf") or 0) + 1) if f.get("esc") and now - float(f.get("up_at") or 0.0) < 12 else int(f.get("nf") or 0); f["esc"] = 0      # nf = số lần thử vượt mức cũ mà trượt
    return int(c)

def rtc_rad(f, now, loss):
    """20/12g: mất gói này là do MẤT SÓNG THOÁNG QUA chứ không phải quá tải? Đường từng chở sạch P kbps (≥ 4 giây trong 2 phút qua) mà đang gửi S
       thì quá tải chỉ làm rớt cỡ 1 − P/S; rớt nhiều hơn hẳn = sóng mất. Giữa 2 lần phải có ≥ 3 giây chạy sạch ở mức đó; > 4 lần / phút → thôi, hạ như thường."""
    pv = f.get("pv") or (); S = max(1, int(f.get("smx") or 0)); t0 = float(f.get("rd_t") or 0.0)
    if not f.get("smx") or len(pv) < 5 or len([1 for t in f.get("rd", ()) if now - t < 60]) >= 4: return False
    P = sorted((x[1] for x in pv), reverse=True)[3]
    if loss < max(0.25, max(0.0, 1.0 - P / S) + 0.2): return False
    return now - t0 > 120 or sum(1 for x in pv if x[0] > t0 and x[1] >= 0.8 * S) >= 3


def rtc_ev(s, now, j, loss):
    """20/12b: số liệu mạng CÓ ĐỦ BẰNG CHỨNG không → (tỉ lệ mất gói thật, đang gửi đáng kể?, đang dùng tới mức hiện tại?).
       RR chỉ có tỉ lệ (phần 256) + tổng số gói mất: số gói của lần báo = gói mất thêm / tỉ lệ. Gộp 3 giây; < RTC_EV_PK gói hoặc < 3 gói mất → 0."""
    f = s._fq_get(); cur = int(s.kbps_cur or 0)
    try: sent = int(j["kbps"]); tot = int(j["lost"])
    except (KeyError, TypeError, ValueError): return loss, True, True     # cbrtc cũ không có số → tin như trước
    w = f.setdefault("ev", collections.deque(maxlen=8)); p0 = f.get("lost0"); f["lost0"] = tot
    dl = 0 if p0 is None else (tot - p0) & 0xFFFFFF                       # TotalLost = số có dấu 24 bit
    if dl >= 0x800000: dl = 0
    est = sent / 9.6                                                      # ~1200 byte / gói
    n = dl / loss if dl and loss > 0 else (0.0 if loss > 0 else est)      # loss > 0 mà tổng không tăng = báo cáo cũ đọc lại → không tính lần 2
    w.append((now, dl, n, sent))
    while w and now - w[0][0] > 3.2: w.popleft()
    if f["drop_t"] and now - f["drop_t"] < 1.6: w.clear(); return 0.0, True, True       # báo cáo còn trên đường là của mức CŨ → không hạ chồng
    nl, nn = sum(x[1] for x in w), sum(x[2] for x in w); mx = max(x[3] for x in w); f["smx"] = mx; f["nn"] = nn
    return (min(1.0, (nl - nl ** 0.5) / nn) if nn >= RTC_EV_PK and nl >= 3 else 0.0), mx >= max(250, cur * 0.2), mx >= cur * 0.45   # trừ sai số thống kê √n
RTC_BUF_MAX = 8 << 20                                                   # cbrtc đọc không kịp (máy chủ quá tải) → bỏ khung thay vì dồn bộ nhớ
# 01/01r5 · #162 — CLOUD PHONE MẠNG YẾU 1 LÚC RỒI KHÔNG NÉT LẠI: từ 28/12 cloud phone nén bằng NVIDIA NVENC (hoặc x264) qua ffmpeg
#   (class Encoder), không phải ScrcpyVideo nên _rtc_fast_ok() = False → rơi về luật cũ: (1) hạ oan vì ước lượng GCC thấp dù mất 0 % gói,
#   không trễ dồn; (2) chỉ nâng qua _may_raise() 45 giây/bậc ×1,25 (5–8 phút mới nét lại, có phiên nằm ở 180 kbps > 6 phút, mức thấp còn nhớ
#   sang máy khác). Nay: bộ điều « nấc lớn » (_rtc_step) cho bộ nén không đổi bitrate tại chỗ + đổi bộ nén KHÔNG đứng hình (_seam_start:
#   bật bộ mới song song, chờ khung khoá đầu rồi mới cắt bộ cũ). Đặt ngay sau RTC_BUF_MAX để giữ nguyên đoạn dùng chung với real_stream.py.
RTC_STEP = str(C.get("STREAM_RTC_STEP", "1")).strip() != "0"            # 01/01r5 · #162: bộ điều nấc lớn cho bộ nén ffmpeg (NVENC / x264). 0 = luật cũ
RTC_STEP_GOOD = (4, 8, 16, 32, 60)                                       # số giây yên phải có trước khi nâng, theo số lần nâng hỏng liền trước
RTC_STEP_K = (1.8, 1.5, 1.35, 1.3, 1.25)                                 # dò lên mỗi lần nhân bấy nhiêu, theo số lần nâng hỏng liền trước
RTC_STEP_CN = (4, 8, 14, 25, 45)                                         # 01/01r8 · #162: số giây yên trước khi dò vượt sức đường đo được, theo số lần dò hỏng
RTC_STEP_CK = (1.6, 1.5, 1.45, 1.4, 1.35)                                # 01/01r8 · #162: dò vượt mỗi lần nhân bấy nhiêu, theo số lần dò hỏng
SEAM_ON = str(C.get("STREAM_SEAM", "1")).strip() != "0"                 # 01/01r5 · #162: đổi bộ nén không đứng hình (bật bộ mới song song rồi mới bỏ bộ cũ)
SEAM_WAIT_S = max(0.5, min(6.0, _float_conf("STREAM_SEAM_WAIT_S", 2.5)))


_RTCF = {"ok": None, "t": 0.0, "lock": threading.Lock()}
_RVPS = {"key": "", "ip": "", "t": 0.0}


def rtc_vps_addr():
    """06/12e: (IP v4, cổng) của đường UDP qua VPS trung chuyển (RELAY_UDP do vnrelay ghi khi frpc có đường n<N>-udp) — chưa có → None.
       Tên miền → IP (nhớ 5 phút; lỗi phân giải thì dùng IP cũ). Chạy trong luồng phụ (getaddrinfo chặn)."""
    v = relay_now()[2] and RELAY_UDP
    if not v or ":" not in v: return None
    h, _, p = v.rpartition(":")
    h = h.strip().strip("[]")
    try: port = int(p)
    except ValueError: return None
    if not (1 <= port <= 65535) or not h: return None
    now = time.time()
    if _RVPS["key"] != v or now - _RVPS["t"] > 300 or not _RVPS["ip"]:
        ip = ""
        if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", h): ip = h
        else:
            try: ip = socket.getaddrinfo(h, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4][0]
            except (OSError, IndexError): ip = _RVPS["ip"] if _RVPS["key"] == v else ""
        _RVPS.update(key=v, ip=ip, t=now)
    return (_RVPS["ip"], port) if _RVPS["ip"] else None


RTC_VPS_PRIO_TURN = 1000


def rtc_sdp_add_vps(sdp, addr):
    """06/12e + 10/12aa: thêm 1 ứng viên "relay" = VPS:cổng vào mỗi m= của answer. Gói tới VPS:cổng → frps → frpc → 127.0.0.1:<cổng cbrtc>.
       Nếu answer (trước khi thêm) đã có ứng viên "typ relay" (TURN thật) → dùng ưu tiên RTC_VPS_PRIO_TURN (1000) để trình duyệt chọn TURN
       trước, frp làm dự phòng; ngược lại giữ 16777215 (nối thẳng P2P được thì vẫn ưu tiên P2P). Không có m= / đã có địa chỉ này → giữ nguyên."""
    if not addr or not sdp: return sdp
    ip, port = addr
    nl = "\r\n" if "\r\n" in sdp else "\n"
    lines = sdp.split(nl)
    if any(l.startswith("a=candidate") and f" {ip} {port} " in l for l in lines): return sdp
    prio = RTC_VPS_PRIO_TURN if any(l.startswith("a=candidate") and " typ relay" in l for l in lines) else 16777215
    cand = f"a=candidate:cbvps 1 udp {prio} {ip} {port} typ relay raddr 0.0.0.0 rport 0"
    out, sec = [], []
    def flush():
        if not sec: return
        if sec[0].startswith("m="):
            idx = None
            for i, l in enumerate(sec):
                if l.startswith("a=candidate"): idx = i + 1
            if idx is None:
                for i, l in enumerate(sec):
                    if l.startswith("a=ice-pwd") or l.startswith("a=ice-ufrag"): idx = i + 1
            if idx is None: idx = len(sec)
            while idx > 1 and idx == len(sec) and sec[idx - 1] == "": idx -= 1
            sec.insert(idx, cand)
        out.extend(sec); sec.clear()
    for l in lines:
        if l.startswith("m="): flush()
        sec.append(l)
    flush()
    return nl.join(out)


def ensure_cbrtc():
    """cbrtc.exe đúng md5 ghim ở RTC_FILE (thiếu / sai bản → tải từ GitHub như cbvideo.jar). True = chạy được. Tải hỏng → 10 phút sau thử lại."""
    fn, want = RTC_FILE
    with _RTCF["lock"]:
        if _md5_file(RTC_EXE) == want: _RTCF["ok"] = True; return True
        if _RTCF["ok"] is False and time.time() - _RTCF["t"] < 600: return False
        _RTCF["t"] = time.time()
        for url, hdr in ((CBV_API + fn, {"Accept": "application/vnd.github.raw", "User-Agent": "BlueRoblox"}),
                         (CBV_RAW + fn + f"?t={int(time.time())}", {"User-Agent": "BlueRoblox", "Cache-Control": "no-cache"})):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=hdr), timeout=120) as r: d = r.read()
                if hashlib.md5(d).hexdigest() != want: continue
                with open(RTC_EXE + ".tmp", "wb") as f: f.write(d)
                for _ in range(20):                       # cbrtc cũ còn chạy (vừa bật lại bluestream) → chờ nó thoát
                    try: os.replace(RTC_EXE + ".tmp", RTC_EXE); break
                    except PermissionError: time.sleep(1)
                else:
                    raise OSError("cbrtc.exe cũ đang chạy, chưa thay được")
                _RTCF["ok"] = True
                log(f"đường UDP: đã tải {fn} ({len(d)} byte, md5 {want[:8]}…)")
                return True
            except Exception as e:
                why = repr(e)[:120]
        _RTCF["ok"] = False
        log(f"đường UDP: chưa tải được {fn} đúng bản (md5 {want[:8]}…) → web dùng TCP như cũ, 10 phút sau thử lại")
        return False


def _rtc_free_port():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", 0)); return s.getsockname()[1]
    finally:
        s.close()


_CF_TURN_CACHE = {"t": 0.0, "ice": [], "err_t": 0.0}
_CF_TURN_STUN = [{"urls": ["stun:stun.l.google.com:19302"]}, {"urls": ["stun:stun.cloudflare.com:3478"]}]
_CF_SB_CACHE = {"t": 0.0, "id": "", "tok": "", "on": False, "mode": "cell", "quota_gb": 1000.0, "park_pct": 95.0, "offset_gb": 0.0, "offset_month": "", "fleet_gb": 0.0}
CF_BW_F = os.path.join(B, "logs", "cf_turn_bw.json")
_CF_BW = {"m": "", "bytes": 0, "sessions": 0, "flush_t": 0.0, "sids": set()}
_CF_BW_LOCK = threading.Lock()


def _cf_month(now=None):
    """Tháng hiện tại theo giờ VN (UTC+7) dạng 'YYYY-MM'."""
    t = time.time() if now is None else float(now)
    return time.strftime("%Y-%m", time.gmtime(t + 7 * 3600))


def _cf_bw_load(now=None):
    mo = _cf_month(now)
    with _CF_BW_LOCK:
        if _CF_BW["m"] == mo:
            return
        _CF_BW["m"] = mo; _CF_BW["bytes"] = 0; _CF_BW["sessions"] = 0; _CF_BW["sids"].clear()
        try:
            d = json.load(open(CF_BW_F, encoding="utf-8"))
            if isinstance(d, dict) and d.get("m") == mo:
                _CF_BW["bytes"] = max(0, int(d.get("bytes") or 0))
                _CF_BW["sessions"] = max(0, int(d.get("sessions") or 0))
        except Exception:
            pass


def cf_bw_add(dbytes, sid=0, now=None):
    """14/12c: cộng dồn lưu lượng đi qua Cloudflare 1.1.1.1 TURN (×1,08 tính thêm phần đầu gói RTP/SRTP/STUN để cảnh báo sớm)."""
    try:
        db = int(dbytes or 0)
    except (TypeError, ValueError):
        return
    if db <= 0:
        return
    now = time.time() if now is None else float(now)
    _cf_bw_load(now)
    mo = _cf_month(now)
    flush = False
    with _CF_BW_LOCK:
        if _CF_BW["m"] != mo:
            _CF_BW["m"] = mo; _CF_BW["bytes"] = 0; _CF_BW["sessions"] = 0; _CF_BW["sids"].clear()
        _CF_BW["bytes"] += int(db * 1.08)
        if sid and sid not in _CF_BW["sids"]:
            _CF_BW["sids"].add(sid)
            _CF_BW["sessions"] += 1
            if len(_CF_BW["sids"]) > 5000:
                _CF_BW["sids"].clear()
        if now - _CF_BW["flush_t"] >= 30.0:
            _CF_BW["flush_t"] = now
            snap = {"m": _CF_BW["m"], "bytes": _CF_BW["bytes"], "sessions": _CF_BW["sessions"], "t": int(now)}
            flush = True
    if flush:
        try:
            os.makedirs(os.path.dirname(CF_BW_F), exist_ok=True)
            tmp = CF_BW_F + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(snap, f)
            os.replace(tmp, CF_BW_F)
        except Exception:
            pass


def cf_bw_snapshot(now=None):
    """Bản tóm tắt lưu lượng 1.1.1.1 trong tháng hiện tại cho logs/routes.json → Admin cộng gộp mọi máy chủ."""
    now = time.time() if now is None else float(now)
    _cf_bw_load(now)
    live = 0
    try:
        for x in list(SESSIONS.values()):
            if not getattr(x, "closed", False) and getattr(x, "rtc_on", False) and getattr(x, "rtc_turn_src", "") == "cf":
                live += 1
    except Exception:
        pass
    with _CF_BW_LOCK:
        gb = round(_CF_BW["bytes"] / 1e9, 3)
        if gb <= 0 and live == 0 and _CF_BW["sessions"] == 0:
            return None
        return {"m": _CF_BW["m"], "gb": gb, "live": live, "s": _CF_BW["sessions"]}


def _cf_turn_sync_sb(force=False):
    """14/12c: đồng bộ cấu hình & mã 1.1.1.1 (Cloudflare Realtime TURN) từ Supabase (cloud_relay id=99 + settings.data.cf_turn) mỗi 60s.
       Mã bí mật chỉ nằm trong cloud_relay (RLS chặn khách), KHÔNG nằm trong settings."""
    now = time.time()
    if not force and now - _CF_SB_CACHE["t"] < 60:
        return _CF_SB_CACHE
    _CF_SB_CACHE["t"] = now
    if not SB or not KEY or SELFTEST:
        return _CF_SB_CACHE
    hdr = {"apikey": KEY, "Authorization": "Bearer " + KEY, "User-Agent": "CloudBlue/14.12c"}
    try:
        with urllib.request.urlopen(urllib.request.Request(SB + "/rest/v1/settings?id=eq.1&select=data", headers=hdr), timeout=6) as r:
            rows = json.loads(r.read().decode("utf-8", "replace"))
        cf = ((rows[0].get("data") or {}).get("cf_turn") if rows and isinstance(rows[0], dict) else None) or {}
        if isinstance(cf, dict):
            _CF_SB_CACHE["on"] = bool(cf.get("enabled"))
            _CF_SB_CACHE["mode"] = "all" if str(cf.get("mode") or "") == "all" else "cell"
            try: _CF_SB_CACHE["quota_gb"] = max(10.0, float(cf.get("quota_gb") or 1000.0))
            except (TypeError, ValueError): _CF_SB_CACHE["quota_gb"] = 1000.0
            try: _CF_SB_CACHE["park_pct"] = max(50.0, min(100.0, float(cf.get("park_pct") or 95.0)))
            except (TypeError, ValueError): _CF_SB_CACHE["park_pct"] = 95.0
            try: _CF_SB_CACHE["offset_gb"] = max(0.0, float(cf.get("offset_gb") or 0.0))
            except (TypeError, ValueError): _CF_SB_CACHE["offset_gb"] = 0.0
            _CF_SB_CACHE["offset_month"] = str(cf.get("offset_month") or "")
    except Exception:
        pass
    try:
        with urllib.request.urlopen(urllib.request.Request(SB + "/rest/v1/cloud_relay?id=eq.99&select=addr,token,host", headers=hdr), timeout=6) as r:
            rows = json.loads(r.read().decode("utf-8", "replace"))
        if rows and isinstance(rows[0], dict) and rows[0].get("host") == "cf-turn.cloudblue.invalid":
            nid = str(rows[0].get("addr") or "").strip()
            ntok = str(rows[0].get("token") or "").strip()
            if (nid, ntok) != (_CF_SB_CACHE["id"], _CF_SB_CACHE["tok"]):
                _CF_SB_CACHE["id"], _CF_SB_CACHE["tok"] = nid, ntok
                _CF_TURN_CACHE["t"] = 0.0
        else:
            _CF_SB_CACHE["id"], _CF_SB_CACHE["tok"] = "", ""
    except Exception:
        pass
    try:
        mo = _cf_month(now)
        with urllib.request.urlopen(urllib.request.Request(SB + "/rest/v1/cloud_nodes?select=cf:metrics-%3Eroutes-%3Ecf_bw", headers=hdr), timeout=6) as r:
            ns = json.loads(r.read().decode("utf-8", "replace"))
        tot = 0.0
        for nd in (ns or []):
            cfb = nd.get("cf") if "cf" in nd else ((nd.get("metrics") or {}).get("routes") or {}).get("cf_bw")      # 02/01r6: chỉ hỏi đúng ô này (trước: cả số đo 75 KB mỗi phút mỗi server)
            if isinstance(cfb, dict) and cfb.get("m") == mo:
                tot += max(0.0, float(cfb.get("gb") or 0.0))
        _CF_SB_CACHE["fleet_gb"] = tot
    except Exception:
        pass
    return _CF_SB_CACHE


def _cf_bw_over_quota(now=None):
    """True khi tổng lưu lượng 1.1.1.1 tháng này (cả dàn + số bù) đã chạm ngưỡng tự dừng (mặc định 95% của 1000 GB)."""
    mo = _cf_month(now)
    _cf_bw_load(now)
    with _CF_BW_LOCK:
        loc_gb = _CF_BW["bytes"] / 1e9
    quota = float(_CF_SB_CACHE.get("quota_gb") or 1000.0)
    park = float(_CF_SB_CACHE.get("park_pct") or 95.0)
    off = float(_CF_SB_CACHE.get("offset_gb") or 0.0) if _CF_SB_CACHE.get("offset_month") in ("", mo) else 0.0
    used = max(loc_gb, float(_CF_SB_CACHE.get("fleet_gb") or 0.0)) + off
    return quota > 0 and (used / quota) * 100.0 >= park


def turn_rest_cred(key, ttl=86400, now=None):
    """14/12a: sinh cặp (username, credential) tạm chuẩn coturn use-auth-secret (HMAC-SHA1). Không bao giờ lộ khoá gốc."""
    exp = int((time.time() if now is None else now) + max(300, int(ttl)))
    user = f"{exp}:cb"
    cred = base64.b64encode(hmac.new(str(key).encode("ascii"), user.encode("ascii"), hashlib.sha1).digest()).decode("ascii")
    return user, cred


def _cf_turn_creds_cfg():
    """Đọc CF_TURN_ID / CF_TURN_TOKEN từ cloudphone.conf (ưu tiên) hoặc từ Supabase (cloud_relay id=99 khi Admin bật 1.1.1.1).
       Tự dừng khi băng thông tháng chạm ngưỡng park_pct (mặc định 95%) để không phát sinh phí vượt 1 TB."""
    if _cf_bw_over_quota():
        return "", ""
    cid = str(globals().get("CF_TURN_ID") or "").strip()
    tok = str(globals().get("CF_TURN_TOKEN") or "").strip()
    if cid and tok: return cid, tok
    if _CF_SB_CACHE.get("on") and _CF_SB_CACHE.get("id") and _CF_SB_CACHE.get("tok"):
        return _CF_SB_CACHE["id"], _CF_SB_CACHE["tok"]
    return "", ""


def _is_priv_host(h):
    """True nếu host là IPv4 mạng nội bộ (RFC1918 — dùng cho máy chủ cùng LAN với trạm nhà h1)."""
    s = str(h or "").strip()
    return bool(re.match(r"^(?:10\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)", s))


def _pub_turn_url(tu):
    """Nếu RELAY_TURN trỏ IP LAN nội bộ của trạm nhà h1 → đổi sang IP công khai (RELAY_DIRECT) khi gửi cho khách ngoài mạng."""
    if not tu.startswith("turn:"): return tu
    rest = tu[5:]
    hp, sep, q = rest.partition("?")
    h, _, p = hp.rpartition(":")
    if h and _is_priv_host(h):
        rd = str(globals().get("RELAY_DIRECT") or "").strip()
        pub_h = rd.rsplit(":", 1)[0].strip() if ":" in rd else rd
        if pub_h and not _is_priv_host(pub_h):
            return f"turn:{pub_h}:{p}" + (sep + q if sep else "")
    return tu


def cf_turn_ice(force=False):
    """14/12a · #144: lấy danh sách ICE Cloudflare Realtime TURN (Anycast HN/HCM — y hệt mạng 1.1.1.1, 1 TB/tháng miễn phí).
       Cache 12 giờ (TTL 24 giờ). Không có cấu hình hoặc lỗi mạng → trả [] êm, không bao giờ log token."""
    cid, tok = _cf_turn_creds_cfg()
    if not cid or not tok: return []
    now = time.time()
    if not force and _CF_TURN_CACHE["ice"] and now - _CF_TURN_CACHE["t"] < 43200:
        return list(_CF_TURN_CACHE["ice"])
    if not force and _CF_TURN_CACHE["err_t"] and now - _CF_TURN_CACHE["err_t"] < 300:
        return list(_CF_TURN_CACHE["ice"])
    url = f"https://rtc.live.cloudflare.com/v1/turn/keys/{urllib.parse.quote(cid, safe='')}/credentials/generate-ice-servers"
    try:
        req = urllib.request.Request(
            url,
            data=json.dumps({"ttl": 86400}).encode("utf-8"),
            headers={"Authorization": "Bearer " + tok, "Content-Type": "application/json", "User-Agent": "CloudBlue/14.12a"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=8) as r:
            j = json.loads(r.read().decode("utf-8", "replace"))
        raw = j.get("iceServers") if isinstance(j, dict) else None
        if isinstance(raw, dict): raw = [raw]
        out = []
        for it in (raw or []):
            if not isinstance(it, dict): continue
            urls = it.get("urls")
            if isinstance(urls, str): urls = [urls]
            urls = [str(u).strip() for u in (urls or []) if isinstance(u, str) and str(u).strip().startswith(("stun:", "turn:", "turns:"))]
            if not urls: continue
            entry = {"urls": urls}
            if it.get("username"): entry["username"] = str(it["username"])
            if it.get("credential"): entry["credential"] = str(it["credential"])
            out.append(entry)
        if out:
            _CF_TURN_CACHE.update(t=now, ice=out, err_t=0.0)
            return list(out)
    except Exception:
        _CF_TURN_CACHE["err_t"] = now
    return list(_CF_TURN_CACHE["ice"])


def client_ice_servers(for_cell=False, now=None):
    """14/12a · #144: danh sách iceServers gửi xuống Client (Web / Android / PC).
       Trước đây Client chỉ có 2 STUN → mạng 4G/5G chặn UDP cổng cao 40000-40999 là rớt thẳng về TCP.
       Nay cấp thêm TURN tạm thời hạn 24h (Cloudflare Anycast TURN UDP/TCP/TLS-443 + TURN VPS UDP + TURNS TLS 5349)."""
    out = [{"urls": u["urls"]} for u in _CF_TURN_STUN]
    if not globals().get("RTC_TURN", True): return out
    if for_cell:
        for cf in (cf_turn_ice() if _cf_turn_creds_cfg()[0] else []):
            out.append(cf)
        tv = str(globals().get("RELAY_TURN_VPS") or "").strip()
        tvk = str(globals().get("RELAY_TURN_VPS_KEY") or "").strip()
        if tv.startswith("turn:") and tvk:
            u, p = turn_rest_cred(tvk, now=now)
            out.append({"urls": [tv], "username": u, "credential": p})
        tt = str(globals().get("RELAY_TURN_TLS") or "").strip()
        ttk = str(globals().get("RELAY_TURN_TLS_KEY") or "").strip()
        if (tt.startswith("turns:") or tt.startswith("turn:")) and ttk:
            u, p = turn_rest_cred(ttk, now=now)
            out.append({"urls": [tt], "username": u, "credential": p})
    else:
        if _CF_SB_CACHE.get("mode") == "all" and _cf_turn_creds_cfg()[0]:
            for cf in cf_turn_ice():
                out.append(cf)
        tu = str(globals().get("RELAY_TURN") or "").strip()
        tk = str(globals().get("RELAY_TURN_KEY") or "").strip()
        if tu.startswith("turn:") and tk:
            u, p = turn_rest_cred(tk, now=now)
            out.append({"urls": [_pub_turn_url(tu)], "username": u, "credential": p})
    return out


def has_cell_relay():
    """True khi máy chủ có ít nhất 1 tuyến Relay chất lượng cao cho 4G/5G (Cloudflare TURN / TURN VPS / TURNS TLS)."""
    if not globals().get("RTC_TURN", True) or not globals().get("RTC_CELL_RELAY", True): return False
    if str(globals().get("RELAY_TURN_VPS") or "").startswith("turn:") and globals().get("RELAY_TURN_VPS_KEY"): return True
    if str(globals().get("RELAY_TURN_TLS") or "").startswith(("turns:", "turn:")) and globals().get("RELAY_TURN_TLS_KEY"): return True
    if _cf_turn_creds_cfg()[0]: return True
    return False


class RtcHub:
    """Giữ 1 tiến trình cbrtc.exe + 1 đường nội bộ [u32 dài=5+dữ liệu][u8 loại][u32 sid][dữ liệu]. ready = đang nối.
       Mỗi phiên web mở UDP có 1 sid riêng; cbrtc chết → mọi phiên về TCP, bật lại cbrtc sau 5 giây (lỗi lặp lại thì chờ lâu dần, ≤ 10 phút)."""
    T_AUTH, T_OFFER, T_AU, T_CLOSE, T_CONF = 0x00, 0x01, 0x02, 0x03, 0x04
    R_HELLO, R_ANSWER, R_STATE, R_PLI, R_STATS, R_IN, R_CONG = 0x80, 0x81, 0x82, 0x83, 0x84, 0x85, 0x86

    def __init__(self):
        self.ready = False; self.w = None; self.proc = None; self.ver = ""; self.pub = ""
        self.caps = set(); self.conf_sent = None
        self.sess = {}; self.pend = {}; self.nsid = 0; self.drop = 0; self.opened = 0; self.why = "chưa bật"

    def _send(self, t, sid, *parts):
        w = self.w
        if w is None or w.is_closing(): return False
        n = sum(len(x) for x in parts)
        w.write(struct.pack(">IBI", 5 + n, t, sid))
        for x in parts: w.write(x)
        return True

    def _push_conf(self):
        """10/12aa + 13/12b + 14/12a: gửi cấu hình TURN (+ TURN VPS + TURNS TLS + Cloudflare TURN Anycast) cho cbrtc. Không bao giờ in khoá."""
        try: relay_now()
        except Exception: pass
        if "turn" not in self.caps: return
        cur_t = (RELAY_TURN, RELAY_TURN_KEY) if (RTC_TURN and RELAY_TURN.startswith("turn:") and RELAY_TURN_KEY) else ("", "")
        has_vr = "vpsrelay" in self.caps
        has_mi = "multiice" in self.caps
        cur_v = (RELAY_TURN_VPS, RELAY_TURN_VPS_KEY) if (has_vr and RTC_TURN and RTC_CELL_RELAY and RELAY_TURN_VPS.startswith("turn:") and RELAY_TURN_VPS_KEY) else ("", "")
        cur_tls = (RELAY_TURN_TLS, RELAY_TURN_TLS_KEY) if (has_mi and RTC_TURN and RTC_CELL_RELAY and RELAY_TURN_TLS.startswith(("turns:", "turn:")) and RELAY_TURN_TLS_KEY) else ("", "")
        cf_ice = cf_turn_ice() if (has_mi and RTC_TURN and RTC_CELL_RELAY and _cf_turn_creds_cfg()[0]) else []
        cf_sig = tuple((tuple(x.get("urls") or ()), x.get("username") or "") for x in cf_ice)
        cur = (cur_t, cur_v, cur_tls, cf_sig) if has_mi else ((cur_t, cur_v) if has_vr else cur_t)
        if cur == self.conf_sent: return
        msg = {"turn": cur_t[0], "key": cur_t[1]}
        if has_vr:
            msg["turn_vps"] = cur_v[0]
            msg["key_vps"] = cur_v[1]
        if has_mi:
            msg["turn_tls"] = cur_tls[0]
            msg["key_tls"] = cur_tls[1]
            msg["ice_extra"] = cf_ice
        if self._send(self.T_CONF, 0, json.dumps(msg).encode()):
            self.conf_sent = cur
            th = cur_t[0][5:].split("?", 1)[0].split(":", 1)[0] if cur_t[0] else ""
            tvh = cur_v[0][5:].split("?", 1)[0].split(":", 1)[0] if cur_v[0] else ""
            log("đường UDP: gửi cấu hình TURN cho cbrtc — " + ("bật " + th if cur_t[0] else "tắt")
                + (f" · TURN VPS 4G/5G: {tvh}" if tvh else "")
                + (f" · TURNS TLS: bật" if cur_tls[0] else "")
                + (f" · Cloudflare TURN 1.1.1.1: {len(cf_ice)} mục" if cf_ice else ""))

    async def offer(self, s, sdp, kbps, vps=False):
        """→ {"sid", "sdp", "pd", "vps"} hoặc {"err"}. Đợi cbrtc trả lời ≤ 8 giây."""
        if not self.ready: return {"err": "đường UDP chưa sẵn sàng (" + self.why + ")"}
        self._push_conf()
        self.nsid = self.nsid % 0x7FFFFFF0 + 1; sid = self.nsid
        fut = asyncio.get_running_loop().create_future()
        self.pend[sid] = fut; self.sess[sid] = s
        o = {"sdp": sdp, "kbps": int(kbps or 0)}
        is_cell = rtc_mob(s)                              # 20/12b: + iPhone / Android không báo loại mạng
        _pd_w = globals().get("RTC_PD_WIFI")
        pd_use = RTC_PD if is_cell else (_pd_w if (RTC_PD is not None and _pd_w is not None) else RTC_PD)
        if pd_use: o["pd"] = pd_use                       # 22/12a: 4G/5G 10..100 ms · Wi-Fi 10..80 ms (bộ đệm tự co giãn theo mạng, không bao giờ 0)
        if vps and "vpsrelay" in self.caps: o["vps"] = True  # 13/12b: khách 4G/5G → ưu tiên TURN VPS (ICETransportPolicyRelay)
        self._send(self.T_OFFER, sid, json.dumps(o).encode())
        try:
            j = await asyncio.wait_for(fut, 8)
        except asyncio.TimeoutError:
            j = {"err": "cbrtc không trả lời"}
        finally:
            self.pend.pop(sid, None)
        if isinstance(j, dict) and j.get("sdp"):
            self.opened += 1
            out = {"sid": sid, "sdp": str(j["sdp"]), "pd": j.get("pd")}
            if j.get("vps"): out["vps"] = True
            return out
        self.close(sid)
        return {"err": str((j or {}).get("err") or "?")[:200]}

    def au(self, sid, key, pts, data):
        """1 khung H.264 (Annex-B, có SPS/PPS ở khung khoá) → cbrtc. Không chờ; hàng đợi nội bộ đầy thì bỏ khung (cbrtc tự xin khung khoá)."""
        w = self.w
        if w is None or sid not in self.sess: return
        try:
            if w.transport.get_write_buffer_size() > RTC_BUF_MAX: self.drop += 1; return
        except Exception: pass
        self._send(self.T_AU, sid, struct.pack(">BQ", 1 if key else 0, int(pts) & 0xFFFFFFFFFFFFFFFF), data)

    def close(self, sid):
        if self.sess.pop(sid, None) is not None: self._send(self.T_CLOSE, sid)
        f = self.pend.pop(sid, None)
        if f is not None and not f.done(): f.set_result({"err": "đã đóng"})

    async def _reader(self, r):
        while True:
            n, t, sid = struct.unpack(">IBI", await r.readexactly(9))
            if n < 5 or n > (16 << 20): raise ValueError(f"khung nội bộ sai ({n})")
            body = await r.readexactly(n - 5) if n > 5 else b""
            if t == self.R_HELLO:
                h = json.loads(body or b"{}")
                self.ver = str(h.get("ver") or "?")
                self.caps = set(x for x in (h.get("caps") or []) if isinstance(x, str))
                self._push_conf()
                continue
            if t == self.R_ANSWER:
                f = self.pend.get(sid)
                if f is not None and not f.done(): f.set_result(json.loads(body or b"{}"))
                continue
            s = self.sess.get(sid)
            if s is None: continue
            try:
                if t == self.R_STATE: s._rtc_state(str(json.loads(body or b"{}").get("s") or ""))
                elif t == self.R_PLI: s._rtc_pli()
                elif t == self.R_STATS: s._rtc_stats(json.loads(body or b"{}"))
                elif t == self.R_IN: s._rtc_input(body)
                elif t == self.R_CONG: s._rtc_cong(json.loads(body or b"{}"))
            except Exception as e:
                log(f"đường UDP: lỗi xử lý tin {t:#x} của {getattr(s, 'name', '?')}: {e!r}")

    def _kill(self):
        p, self.proc = self.proc, None
        if p is not None and p.poll() is None:
            try: p.kill(); p.wait(3)
            except Exception: pass

    def _drop_all(self, why):
        self.ready = False; self.caps = set(); self.conf_sent = None
        w, self.w = self.w, None
        if w is not None:
            try: w.close()
            except Exception: pass
        for f in list(self.pend.values()):
            if not f.done(): f.set_result({"err": why})
        self.pend.clear()
        for sid, s in list(self.sess.items()):
            try:
                if getattr(s, "rtc_sid", 0) == sid: s._rtc_stop(why)
            except Exception: pass
        self.sess.clear()

    async def _once(self):
        if not self.pub:
            try: self.pub = await asyncio.wait_for(asyncio.to_thread(public_ip), 20) or ""
            except Exception: self.pub = ""
        port, key = _rtc_free_port(), secrets.token_hex(16)
        args = [RTC_EXE, "-ctl", f"127.0.0.1:{port}", "-udp", str(RTC_UDP_PORT)]
        if self.pub: args += ["-pub", self.pub]
        lf = os.path.join(B, "logs", "cbrtc.log")
        try:
            os.makedirs(os.path.dirname(lf), exist_ok=True)
            if os.path.getsize(lf) > (2 << 20): os.replace(lf, lf + ".1")
        except OSError: pass
        out = open(lf, "ab")
        try:
            self.proc = subprocess.Popen(args, env={**os.environ, "CBRTC_KEY": key}, stdin=subprocess.DEVNULL, stdout=out,
                                         stderr=subprocess.STDOUT, creationflags=NOWIN, cwd=B)
        finally:
            out.close()
        r = w = None
        for _ in range(60):
            if self.proc.poll() is not None: raise RuntimeError(f"cbrtc thoát ngay (mã {self.proc.returncode}) — xem logs\\cbrtc.log")
            try:
                r, w = await asyncio.open_connection("127.0.0.1", port, limit=1 << 20); break
            except OSError:
                await asyncio.sleep(0.1)
        if w is None: raise RuntimeError("không nối được cbrtc")
        try: w.get_extra_info("socket").setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception: pass
        self.caps = set(); self.conf_sent = None
        self.w = w
        self._send(self.T_AUTH, 0, key.encode())
        rd = asyncio.ensure_future(self._reader(r))
        for _ in range(50):                               # đợi lời chào (cbrtc đã nhận khoá)
            if self.ver or rd.done(): break
            await asyncio.sleep(0.1)
        if not self.ver:
            rd.cancel(); raise RuntimeError("cbrtc không chào")
        self.ready = True; self.why = ""
        log(f"đường UDP (WebRTC): BẬT · cbrtc {self.ver} · UDP {RTC_UDP_PORT}" + (f" · IP công cộng {self.pub}" if self.pub else " · chưa biết IP công cộng (chỉ STUN)"))
        try:
            await rd
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            self.ver = ""

    async def run(self):
        """Task nền của main(): bật cbrtc, giữ nó sống. Không bao giờ ném lỗi ra ngoài."""
        delay, fw = 5, False
        while True:
            t0 = time.time(); why = "cbrtc dừng"
            if not await asyncio.to_thread(ensure_cbrtc):
                self.why = "chưa có cbrtc.exe"; await asyncio.sleep(600); continue
            if not fw: fw = True; await asyncio.to_thread(firewall_rtc)
            try:
                await self._once()
            except asyncio.CancelledError:
                self._drop_all("máy chủ dừng"); self._kill(); raise
            except Exception as e:
                why = f"cbrtc lỗi: {e}"
            self.why = why[:120]
            was = self.ready
            self._drop_all(why); self._kill()
            delay = 5 if time.time() - t0 > 300 else min(600, delay * 2 if not was else 5)
            log(f"đường UDP (WebRTC): TẮT ({why[:160]}) — thử bật lại sau {delay} giây")
            await asyncio.sleep(delay)


RTC_HUB = RtcHub()


def firewall_rtc():
    """Cho cbrtc.exe nhận UDP (theo chương trình: ứng viên STUN dùng cổng tạm). Có luật sẵn thì Windows không hỏi 'Cho phép truy cập?'."""
    if not WIN or not os.path.isfile(RTC_EXE): return
    nm = "CloudBlue cbrtc UDP"
    try:
        subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={nm}"], capture_output=True, creationflags=NOWIN, timeout=20)
        subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={nm}", "dir=in", "action=allow", "protocol=UDP",
                        f"program={RTC_EXE}", "enable=yes"], capture_output=True, creationflags=NOWIN, timeout=20)
    except Exception: pass


# ================================================================ Phiên xem 1 máy
SESSIONS = {}
CTL_SESS = {}                                                # 14/12a · #144: token 32 hex → Session (kênh điều khiển phụ Dual-WS tách riêng Touch/Ping khỏi TCP video)


class Closed(Exception):
    pass


class Session:
    is_preview = False
    a9 = False; _wk_t = 0.0; n_keyfix = 0          # mặc định cho mọi phiên (kể cả phiên dựng thiếu __init__) — __init__ đặt lại theo máy
    fps_over = 1.0; _fw = None                     # 16/11c: Android gửi nhiều khung hơn đã xin bao nhiêu lần · cửa sổ đo
    dl = 0; net = ""; ceil_kbps = 0; ceil_until = 0.0; ceil_s = 0.0; t_rate0 = 0.0; prodlog = None      # 16/11 (như trên)
    kf_legacy = False; kf_probe = False; vid_ok_t = 0.0
    n_in = 0; n_restart = 0; n_seam = 0; dr = None             # 27/11e: số khung bộ nén ra · số lần bật lại bộ nén · 01/01r5: đổi êm · bỏ khung vì đâu (thông số cho app / web)
    n_kreq = 0; _kq_t = 0.0                        # 27/11f: số lần xin khung khoá cbvideo · lúc xin gần nhất
    cbv_req = ""                                   # 27/11f: "1" / "0" = phiên ép cbvideo / scrcpy (web ?cbv=)
    want_rtc = False; rtc_sid = 0; rtc_on = False; rtc_on_t = 0.0; rtc_bad = 0; rtc_boost = False; rtc_n = 0; rtc_in_n = 0   # 06/12a (mặc định)
    rtc_st = None; rtc_cst = None; rtc_path = ""; _vt_noted = False

    def _want_cbv(self):
        """Phiên này có lấy hình bằng cbvideo không: máy Android 9 + chế độ (on: mọi phiên trừ ?cbv=0 · test: chỉ phiên ?cbv=1)."""
        if not self.a9 or self.is_preview or A9_CBV_MODE == "off" or self.cbv_req == "0": return False
        return A9_CBV_MODE == "on" or self.cbv_req == "1"

    def _cbv(self):
        """27/11f: phiên đang lấy hình bằng cbvideo (xin được khung IDR ngay → bỏ khung rẻ)."""
        return getattr(self.enc, "enc", "") == "cbvideo"

    def _ov_want(self):
        """22/12f: bù bộ nén phát vượt mức (OVER_ON) cho phiên này? Chỉ khách 4G/5G (+ điện thoại không báo loại mạng) xem máy ảo;
           Wi-Fi / máy tính / Android 9 / ô xem trước / máy thật như cũ."""
        return bool(OVER_ON and not self.is_preview and not self.a9 and not (self.phone or {}).get("real") and rtc_mob(self))

    def _ov_note(self, now):
        """22/12f: đường UDP đang bù bộ nén phát vượt mức → 1 dòng nhật ký có "đường UDP" (admin/rtclog thấy) khi hệ số đổi ≥ 15 % (≤ 1 dòng / 30 giây)."""
        e = getattr(self, "enc", None)
        if not getattr(e, "ov", False): return
        ov = float(getattr(e, "_over", 1.0) or 1.0); last = self.__dict__.get("_ovn") or (0.0, 1.0)
        if abs(ov - last[1]) >= 0.15 and now - last[0] >= 30:
            self._ovn = (now, ov); k = int(getattr(e, "kbps", 0) or 0)
            log(f"  {self.name}: đường UDP — bộ nén trong máy phát vượt mức {k} kbps → lệnh bộ nén còn {ov * 100:.0f} % ({e._kout(k)} kbps) cho hình gửi đúng mức")

    def _kcmd(self):
        """06/12g: bộ nén xin được khung IDR ngay (cbvideo, hoặc scrcpy bản cbsec đã báo "CBCMD on") → bỏ khung rẻ, không bật lại bộ nén."""
        return self._cbv() or bool(getattr(self.enc, "cmd_ok", False))

    def _rate_live(self, defer=False, up=True):
        """06/12g: chỉ đổi bitrate (cỡ hình / số khung / khai khung không đổi) mà bộ nén nhận lệnh B → đổi TẠI CHỖ, khỏi bật lại (đứng hình).
           defer=True (HẠ vì nghẽn): mức mới phải đổi cả cỡ hình / số khung → vẫn hạ bitrate tại chỗ NGAY (mạng đỡ nghẽn liền, không đứng hình,
           không khung khoá to giữa lúc mạng yếu), giữ cỡ hình; DIMS_LAG_S giây sau mạng vẫn yếu mới bật lại ở cỡ mới (4G thường chỉ chập chờn vài giây).
           22/12c: 4G/5G đang đi UDP mà TĂNG cần đổi cỡ → tăng tại chỗ, giữ cỡ, DIMS_UP_LAG_S giây sau mới đổi cỡ (up=False: tới hạn, đổi luôn).
           True = đã đổi · False = phải bật lại như cũ."""
        e = self.enc
        if not isinstance(e, ScrcpyVideo) or not e.cmd_ok or self.closed: return False
        try:
            ow, oh, fps, kbps = self._dims()
            same = (_scr_max(self.src.cw, self.src.ch, max(ow, oh)) == e.max_size and int(fps) == e.fps and self._decl(fps) == e.decl)
        except Exception:
            return False
        rise = (up and not same and DIMS_UP_LAG_S > 0 and kbps > int(e.kbps or 0) and self.rtc_on and RTC_EV and rtc_mob(self))
        if not same and not rise and not (defer and DIMS_LAG_S > 0 and 0 < kbps < int(e.kbps or 0)): return False
        old = self.kbps
        if not e.set_rate(kbps): return False
        self.kbps = kbps; self.t_rate0 = time.time(); self.n_live = getattr(self, "n_live", 0) + 1
        if same:
            self._dims_due = 0.0
            log(f"  {self.name}: đổi bitrate tại chỗ {old} → {kbps} kbps (không bật lại bộ nén)")
        elif rise:
            self._dims_due = getattr(self, "_dims_due", 0.0) or (time.time() + DIMS_UP_LAG_S)
            log(f"  {self.name}: tăng bitrate tại chỗ {old} → {kbps} kbps, giữ cỡ hình (4G/5G: {DIMS_UP_LAG_S:g} giây sau mới đổi cỡ)")
        else:
            self._dims_due = getattr(self, "_dims_due", 0.0) or (time.time() + DIMS_LAG_S)
            log(f"  {self.name}: hạ bitrate tại chỗ {old} → {kbps} kbps, giữ cỡ hình (mạng vẫn yếu sau {DIMS_LAG_S:g} giây mới đổi cỡ)")
        return True

    def _rtc_idle_key(self, now):
        """06/12g: đường UDP + bộ nén nhận lệnh K: màn hình đứng yên (điện thoại thật Samsung gần như không lặp khung dù scrcpy xin lặp sau
           100 ms — đo S10: 0,25–2,5 khung/giây) quá RTC_IDLE_KEY_S giây chưa có khung → xin 1 khung khoá. Đường UDP luôn có hình
           ≥ 1 khung/giây: app / web không báo "UDP đứng" oan (ngưỡng 2,5 giây) rồi về TCP, mất gói lúc màn đứng yên cũng tự lành ngay."""
        if not self.rtc_on or RTC_IDLE_KEY_S <= 0 or self.closed or self.is_preview: return False
        if not (isinstance(self.enc, ScrcpyVideo) and getattr(self.enc, "cmd_ok", False)): return False
        last = max(float(getattr(self, "t_au", 0.0) or 0.0), float(getattr(self, "rtc_on_t", 0.0) or 0.0), float(self._kq_t or 0.0))
        if now - last < RTC_IDLE_KEY_S: return False
        return self._cbv_key(force=True)

    def _dims_check(self, now):
        """06/12g: đã hạ tại chỗ mà giữ cỡ hình (_rate_live defer) → tới hạn: mức hiện tại vẫn cần cỡ khác thì bật lại; đã về cỡ cũ thì thôi."""
        due = getattr(self, "_dims_due", 0.0)
        if not due or now < due or self.restart_req: return False
        self._dims_due = 0.0
        if self._rate_live(up=False): return False                     # 22/12c: tới hạn → đổi cỡ luôn (không hoãn lần nữa)
        self.restart_req = "dims"                                      # 22/12c: bật lại thẳng ("quality" làm vòng chính gọi _rate_live lần nữa → có thể hoãn tiếp)
        return True

    def _a9slow(self):
        """Android 9 lấy hình bằng scrcpy: bỏ 1 khung = bật lại bộ nén (đắt) → ngưỡng bỏ khung nới ra (27/11e). cbvideo: như máy khác."""
        return self.a9 and not self._kcmd()

    def _ask_key(self, now=None):
        """22/12d (như máy thật 21/12r10): app / web xin khung khoá (đường TCP). Bộ nén hiểu lệnh K → xin tại chỗ (không đứng hình); xin rồi mà
           CBV_KEY_MAX_S giây không có, hoặc bộ nén không hiểu K → bật lại bộ nén như cũ."""
        now = time.time() if now is None else now
        lk = float(getattr(self, "last_key_sent", 0.0) or 0.0)
        if self._kcmd():
            t0 = float(getattr(self, "_ask_t", 0.0) or 0.0)
            if lk >= t0 or now - t0 > 10: self._ask_t = now                   # lần xin mới (lần trước đã có khung khoá / đã cũ)
            elif now - t0 > CBV_KEY_MAX_S and now - self.last_restart > 2.0:
                self._ask_t = now; self.restart_req = "key"; return
            self._cbv_key(); return
        if now - lk > 1.5 and now - self.last_restart > 1.5: self.restart_req = "key"

    def _cbv_key(self, force=False):
        """cbvideo: xin khung IDR (tối đa 4 lần / giây). True = đã gửi lệnh."""
        now = time.time()
        if not self._kcmd() or (not force and now - self._kq_t < CBV_KEY_GAP): return False
        self._kq_t = now
        try: ok = bool(self.enc.request_key())
        except Exception: ok = False
        if ok: self.n_kreq += 1
        return ok

    def __init__(self, link, me, phone, hello, t_hello):
        self.link, self.me, self.phone, self.hello, self.t_hello = link, me, phone, hello, t_hello
        self.pid = phone["id"]; self.name = phone["container"]
        self.serial = phone.get("serial") or f"127.0.0.1:{phone['port']}"      # 28/11e: máy thật → số máy USB (serial adb)
        self.q = q_pick(hello) or "auto"                             # 12/12h · #121: + Siêu nét (uhd) của điện thoại · 12/12i · #124: + Nét 2K (2k)
        self.cur_q = "bal" if self.q == "auto" else self.q
        try: self.fps_req = int(hello.get("fps") or 0); self.maxh_req = int(hello.get("maxh") or 0)
        except (TypeError, ValueError): self.fps_req = self.maxh_req = 0
        self.cbv_req = str(hello.get("cbv") or "").strip()[:1]        # 27/11f: web ?cbv=1 / 0 → ép cbvideo / scrcpy cho phiên này
        if hello.get("rs"): _devsize.pop(self.serial, None)            # 12/12h · #121: web vừa đổi độ phân giải máy (Nâng lên Full HD) → đọc lại cỡ màn hình
        self.kbps_req = 0
        self.loop = asyncio.get_running_loop()
        self.aq = asyncio.Queue(); self.src = None; self.enc = None; self.ctl = None; self.vlock = asyncio.Lock()
        self.ime_w = False; self.ime_n = 0; self.ime_rep = 0; self.ime_due = 0.0; self.ime_th = None; self.ime_ev = threading.Event()   # 12/12c · #112
        self.closed = False; self.last_rx = time.time(); self.last_vid_t = 0.0
        self.os = os_norm(hello.get("os"))                           # 17/12a · #205: OS khách gửi trong HELLO (≤ 24 ký tự; thiếu = "?")
        self._lag_active = False; self._lag_slow = False             # 17/12a · #203: số đo tụt khung phía máy chủ (không phải mạng khách)
        self.sent = 0; self.bytes = 0; self.drop = 0; self.wait_key = True; self.last_restart = 0.0; self.last_key_sent = 0.0
        self.congest = collections.deque(maxlen=20); self.calm_since = time.time(); self.restart_req = None
        self.vw = self.vh = 0; self.gen = 0; self.fps = 30; self.kbps = 0
        self.ack_pts = None; self.ack_t = 0.0; self.lag_ms = 0; self.base_ms = 0.0
        self.kbps_cur = None; self.kbps_cap = PRESETS[self.cur_q][2]; self.rate_t = 0.0
        self._vui_said = False                                # 06/12g: đã ghi nhật ký SPS hình UDP 1 lần
        self.t_au = 0.0                                       # 06/12g: lúc gửi khung cuối qua đường UDP
        self.t_sgap = 0.0                                     # 06/12k: lúc gửi khung đầu sau một quãng máy chủ không gửi > RTC_SGAP_S
        self.rtc_csth = collections.deque(maxlen=6)           # 06/12g: vài nhịp số liệu UDP gần nhất của app (nhật ký lúc về TCP)
        self.rtc_sth = collections.deque(maxlen=6)            # 06/12g: … và của cbrtc (gửi bao nhiêu kbps, hàng chờ)
        self._dims_due = 0.0                                  # 06/12g: đã hạ bitrate tại chỗ, giữ cỡ hình — tới lúc này mạng vẫn yếu mới đổi cỡ (bật lại)
        self.net = str(hello.get("net") or "")[:2]           # app điện thoại báo loại mạng: w = wifi · c = 4G/5G
        try: self.dl = max(0, min(10 ** 6, int(float(hello.get("dl") or 0))))      # app / web báo tốc độ tải ước lượng (kbps) — chỉ để bắt đầu nhẹ
        except (TypeError, ValueError, OverflowError): self.dl = 0
        self.hold_until = 0.0; self.hold_s = 0.0; self.last_cong = 0.0
        self.ceil_kbps = 0; self.ceil_until = 0.0; self.ceil_s = 0.0             # trần vừa đo (kbps) · còn hiệu lực tới lúc · số giây giữ trần
        self.prodlog = collections.deque(); self.t_rate0 = time.time()           # (lúc, byte) bộ nén vừa ra · lúc bắt đầu mức bitrate hiện tại
        self.kf_legacy = _KF_LEGACY.get(self.serial, 0) > time.time(); self.kf_probe = False; self.vid_ok_t = 0.0
        # 06/12a: đường UDP (WebRTC qua cbrtc) — đặt TRƯỚC _kbps_start() để 13/12b khởi đầu nhẹ khi đang chờ nối UDP
        self.want_rtc = bool(hello.get("rtc")) and not self.is_preview and RTC_ON
        self.rtc_sid = 0; self.rtc_on = False; self.rtc_on_t = 0.0; self.rtc_st = {}; self.rtc_cst = {}
        self.rtc_bad = 0; self.rtc_boost = False; self.rtc_n = 0; self.rtc_in_n = 0
        self.rtc_path = ""; self._vt_noted = False
        self._t_wel = 0.0; self._tcp_hs_n = 0; self._tcp_hs_t = 0.0; self._rtc_hs_off = False
        self.kbps_cur = self._kbps_start()
        self._rate_load()
        self.inflight = collections.deque(); self.delivered = collections.deque(); self.lat = collections.deque()
        self.key_grace = 0.0
        self.from_android = bool(phone.get("real"))   # True: Windows không quay được cửa sổ máy này / MÁY THẬT → cả phiên lấy hình thẳng từ Android (scrcpy)
        self.dead = 0                      # số lần scrcpy chết khi CHƯA gửi được khung nào
        self._wn, self._wn_t = -1, time.time()   # số khung cửa sổ lần trước + lúc đổi (canh cửa sổ ngừng ra hình)
        self.t_auth = time.time()          # lần kiểm lại quyền gần nhất (REAUTH_S)
        self._rfps_t = time.time()         # 05/12: mốc đọc logs/real-fps.json cho máy thật
        self.t_start = time.time(); self.why = ""   # lúc mở phiên · lý do đóng (ghi nhật ký cho kiemlag.py)
        self.fail_n = 0; self.fail_t = 0.0  # bật lại hình lỗi liên tiếp (thử lại tại chỗ, không đóng phiên)
        self.a9 = str(phone.get("android") or "").strip() == "9"     # Android 9 = LDPlayer 9 (bộ nén phần mềm, không lặp khung)
        self._wk_t = 0.0; self.n_keyfix = 0  # lúc bắt đầu chờ khung khoá · số lần bật lại bộ nén để lấy khung khoá
        self.gfx = 0                         # 28/11b: 1 = màn thật đang bị giả lập vẽ hỏng (rác màu) → S_STATS gfx → web / app nhắc khởi động lại
        # 05/12c · H: âm thanh (Opus, chỉ bật khi HELLO có "audio":1 và không phải ô xem trước)
        self.want_audio = bool(hello.get("audio")) and not self.is_preview
        self.audio_on = True; self.aud = None; self.aud_q = collections.deque(maxlen=AUDIO_QMAX); self.aud_ev = asyncio.Event()
        self.aud_sent = 0; self._aud_fails = collections.deque(); self._aud_drop_until = 0.0
        self._aud_retry_at = 0.0; self._aud_off_sent = False; self._aud_starting = False
        # 05/12d: im loa máy chính trước khi bật tiếng (cả phiên không xin tiếng) + chặn phím âm lượng
        self._sil_ev = threading.Event(); self._sil_started = False; self._sil_info = None
        self._vol_blk_logged = False

    def _gfx_watch(self):
        """28/11b: (luồng nền của phiên điều khiển) canh màn THẬT bị giả lập vẽ hỏng — 28/11 Máy 12GB: hình nền / icon / ảnh thành rác màu, khách
           không biết phải khởi động lại. Lần đầu sau GFX_FIRST_S giây, rồi mỗi GFX_EVERY_S giây: gfx_probe (2 ảnh chụp thô, nhiễu + đứng yên)."""
        t_next = time.time() + GFX_FIRST_S
        while not self.closed:
            if time.time() < t_next: time.sleep(1.0); continue
            try: bad, v = gfx_probe(self.serial)
            except Exception: bad, v = False, None
            if self.closed: return
            if bad and not self.gfx:
                log(f"🎨 {self.name}: màn hình thật NHIỄU (độ nhiễu {v:.2f}) — giả lập vẽ hỏng → nhắc khách khởi động lại máy")
                gfx_event(self.name, v)                            # 03/12a: phonectl đếm — máy lặp lại thì lần bật kế đổi chế độ vẽ
            elif not bad and self.gfx:
                log(f"🎨 {self.name}: màn hình hết nhiễu" + (f" (độ nhiễu {v:.2f})" if v is not None else ""))
            self.gfx = 1 if bad else 0
            t_next = time.time() + GFX_EVERY_S

    # ---------- 05/12c · H: âm thanh (Opus, không bao giờ làm chậm / hỏng luồng hình) ----------
    def _audio_send_info(self, info):
        if self.closed: return
        try: self.link.send_nowait(S_AUDIO_INFO, json.dumps(info, ensure_ascii=False).encode("utf-8"))
        except Exception: pass

    def _audio_enqueue(self, pts_us, data):
        """Bỏ gói tiếng vào hàng đợi riêng nhỏ (≤ AUDIO_QMAX). Đầy thì bỏ gói CŨ nhất; mạng nghẽn thì bỏ tiếng trước hình."""
        if self.closed or not self.audio_on: return
        if time.time() < self._aud_drop_until or self._behind_ms() > 250 or self.aq.qsize() > 8: return
        if len(self.aud_q) >= AUDIO_QMAX:
            self.aud_q.popleft()
        self.aud_q.append((int(pts_us), data))
        if self.aud_ev is not None: self.aud_ev.set()

    def _on_audio_info(self, gen, info):
        def apply():
            if self.closed: return                     # KHÔNG so self.gen: gen đổi theo mỗi lần bật lại bộ nén HÌNH — luồng tiếng độc lập
            if isinstance(info, dict) and info.get("off"): self._aud_off_sent = True
            self._audio_send_info(info)
        try: self.loop.call_soon_threadsafe(apply)
        except RuntimeError: pass

    def _on_audio_pkt(self, gen, pts_us, data):
        if self.closed or not self.audio_on: return
        try: self.loop.call_soon_threadsafe(self._audio_enqueue, pts_us, data)
        except RuntimeError: pass

    def _on_audio_end(self, gen, err):
        def apply():
            if self.closed or self._aud_off_sent: return
            now = time.time()
            self._aud_fails.append(now)
            while self._aud_fails and now - self._aud_fails[0] > AUDIO_RETRY_WIN:
                self._aud_fails.popleft()
            if len(self._aud_fails) < AUDIO_RETRY_MAX:
                self._aud_retry_at = now + 2.0 * len(self._aud_fails)
                log(f"  [tiếng {self.name}] luồng tiếng dừng ({str(err)[:80] if err else 'EOF'}) → thử lại lần {len(self._aud_fails) + 1}/{AUDIO_RETRY_MAX}")
            else:
                self._aud_off_sent = True
                self._aud_retry_at = 0.0
                log(f"  [tiếng {self.name}] lỗi bắt tiếng {AUDIO_RETRY_MAX} lần / 10 phút → tắt tiếng phiên này")
                self._audio_send_info({"off": "Không bật được âm thanh trên máy này"})
        try: self.loop.call_soon_threadsafe(apply)
        except RuntimeError: pass

    def _audio_decide(self):
        """Kiểm tra có bật tiếng không → (True, '') hoặc (False, lý do tiếng Việt; rỗng = im lặng không gửi gì)."""
        if self.is_preview or not self.want_audio: return False, ""
        if not AUDIO_ON: return False, "Máy chủ đang tắt truyền tiếng"
        maj = android_major(self.phone.get("android"), None if SELFTEST else self.serial)
        if self.a9 or (0 < maj < 11):
            return False, "Máy Android <11 chưa hỗ trợ truyền tiếng"
        return True, ""

    def _silence_start_bg(self):
        """05/12d: ngay khi mở phiên điện thoại (không preview), chạy silence_now(settings=True) trong luồng nền rồi bật _sil_ev."""
        if getattr(self, "_sil_started", False):
            return
        self._sil_started = True
        if self.is_preview or SELFTEST or not IM_LOA:
            if getattr(self, "_sil_ev", None) is not None:
                self._sil_ev.set()
            return
        def _run_sil():
            try:
                r = silence_now(self.serial, settings=True)
                self._sil_info = {"t": int(time.time()), "n": len(r.get("set") or ())}
            except Exception:
                pass
            finally:
                if getattr(self, "_sil_ev", None) is not None:
                    self._sil_ev.set()
        threading.Thread(target=_run_sil, daemon=True).start()

    def _audio_start_bg(self):
        if self.closed or self._aud_starting or self._aud_off_sent: return
        self._aud_starting = True
        try:
            ok, why = self._audio_decide()
            if not ok:
                if why:
                    self._aud_off_sent = True
                    try: self.loop.call_soon_threadsafe(self._audio_send_info, {"off": why})
                    except RuntimeError: pass
                return
            if SELFTEST: return
            if IM_LOA and not self.is_preview:
                if hasattr(self, "_silence_start_bg") and not getattr(self, "_sil_started", False):
                    self._silence_start_bg()
                ev = getattr(self, "_sil_ev", None)
                if ev is not None:
                    ev.wait(8.0)
                if self.closed: return
            g = self.gen
            old = self.aud
            if old is not None:
                try: old.stop()
                except Exception: pass
            a = ScrcpyAudio(self.serial, lambda inf, g=g: self._on_audio_info(g, inf),
                            lambda pts, d, g=g: self._on_audio_pkt(g, pts, d),
                            lambda e, g=g: self._on_audio_end(g, e),
                            bitrate=AUDIO_BITRATE, real=bool(self.phone.get("real")))
            self.aud = a
            if self.closed: a.stop(); return
            if not a.start():
                self._aud_off_sent = True
        except Exception as e:
            if not self.closed:
                self._on_audio_end(self.gen, e)
        finally:
            self._aud_starting = False

    async def _audio_sender(self):
        """Gửi gói tiếng từ hàng đợi riêng; nếu bộ đệm ghi đang đầy thì bỏ tiếng để không bao giờ làm chậm hình."""
        try:
            while not self.closed:
                if not self.aud_q:
                    self.aud_ev.clear()
                    await self.aud_ev.wait()
                    continue
                pts_us, data = self.aud_q.popleft()
                if not self.audio_on or time.time() < self._aud_drop_until: continue
                try:
                    w = getattr(self.link, "w", None)
                    tr = getattr(w, "transport", None)
                    if tr is not None and tr.get_write_buffer_size() > 65536:
                        continue                                     # bộ đệm gửi đang đầy → bỏ tiếng trước hình
                    self.link.send_nowait(S_AUDIO, struct.pack(">Q", pts_us) + data)
                    self.aud_sent += 1
                except Exception:
                    pass
                await asyncio.sleep(0)
        except asyncio.CancelledError:
            pass
        except Exception:
            pass

    # ---------- hình ----------
    def _kbps_start(self):
        """Bitrate lúc bắt đầu (None = trần của mức chất lượng). Tự động + 4G/5G → bắt đầu nhẹ, mạng ổn tự tăng dần.
           Tự động + đường vòng Cloudflare → bắt đầu WS_START_KBPS.
           13/12b · #142: 4G/5G (net='c') hoặc đang chờ mở đường UDP (kể cả Nét / Siêu nét / Nét 2K) → bắt đầu nhẹ
           (≤ CELL_START_KBPS / RTC_INIT_KBPS) để không xả 20 Mbps vào TCP lúc bắt tay UDP hay làm tràn sóng 5G giây đầu."""
        k = AUTO_CELL_KBPS if self.q == "auto" and self.net == "c" else None
        if self.q == "auto" and getattr(self.link, "kind", "") == "ws": k = min(k or WS_START_KBPS, WS_START_KBPS)
        if self.q == "auto" and 0 < self.dl < DL_HINT_MAX:     # app / web tự báo mạng đang yếu → bắt đầu ~60% tốc độ đó, mạng ổn tự tăng
            k = min(k or 10 ** 9, max(START_MIN_KBPS, int(self.dl * 0.6)))     # 06/12g: sàn START_MIN_KBPS (trước MIN_KBPS + 120 = 300)
        if not getattr(self, "is_preview", False):
            cs = globals().get("CELL_START_KBPS", 0)
            if self.net == "c" and cs > 0:
                k = min(k or cs, cs)
            ri = globals().get("RTC_INIT_KBPS", 0)
            if (getattr(self, "want_rtc", False) and RTC_HUB.ready and not getattr(self, "rtc_on", False)
                    and not getattr(self, "_rtc_hs_off", False) and ri > 0):
                ri_use = ri if rtc_mob(self) else max(ri, 3500)      # 14/12c: Wi-Fi bắt đầu 3500 kbps (nét ngay khung đầu, không phải khởi động lại bộ nén)
                k = min(k or ri_use, ri_use)
        return k

    def _adm(self):
        """28/11a: phiên của ADMIN (đã qua is_admin, có mã 2 bước) → được xem thông số kỹ thuật (bộ nén, cách điều khiển, cbvideo…).
           Khách: KHÔNG gửi mấy trường đó — app / web cũ của khách cũng không còn chữ nào lộ cách máy chủ làm (VD "SCRCPY")."""
        return bool((self.me or {}).get("admin"))

    def _enc_name(self):
        return (self.enc.enc if self.enc else "") if self._adm() else ""

    def _rate_key(self, any_phone=False):
        """(khách, máy, loại đường[:loại mạng]). any_phone: mức chung của khách trên loại đường đó (máy nào cũng dùng — mạng của khách là một)."""
        kind = ("rtc" if self.rtc_on else getattr(self.link, "kind", "?")) + (":" + self.net if self.net else "")
        return (str((self.me or {}).get("uid") or ""), "*" if any_phone else self.pid, kind)

    @staticmethod
    def _mem_ok(m, now):
        """Mức nhớ còn dùng được: 15 phút; khách mạng yếu thường xuyên (đã hạ ≥ 2 lần) → RATE_MEM_LONG_S."""
        return bool(m) and (now - m["t"] <= RATE_MEM_S or (int(m.get("n", 0)) >= 2 and now - m["t"] <= RATE_MEM_LONG_S))

    def _rate_load(self):
        """Nối lại (cùng khách + máy + loại đường; máy chưa có mức nhớ thì lấy mức của khách ở máy khác) → bắt đầu ở mức đã dò được,
           giữ nguyên lịch giữ mức + trần vừa đo."""
        if self.q != "auto": return
        now = time.time()
        m = _RATE_MEM.get(self._rate_key())
        if not self._mem_ok(m, now):
            m = _RATE_MEM.get(self._rate_key(any_phone=True))
            if not self._mem_ok(m, now): return
        cur = self.kbps_cur or PRESETS[self.cur_q][2]
        age = now - float(m.get("t", now))
        if age > RATE_FRESH_S:                                 # 17/11e: mức nhớ đã cũ (mạng có thể đã khoẻ) → bắt đầu ≥ RATE_FRESH_KBPS, bỏ trần / giữ cũ
            k = max(int(m["k"]), min(int(cur), RATE_FRESH_KBPS))
            if k < cur: self.kbps_cur = k
            if int(m["k"]) < k:
                log(f"  {self.name}: mức mạng yếu đã nhớ ({int(m['k'])} kbps, {int(age // 60)} phút trước) → bắt đầu {k} kbps, không giữ trần cũ")
            return
        if m["k"] < cur: self.kbps_cur = m["k"]
        self.hold_until, self.hold_s, self.last_cong = m["until"], m["hs"], m["lc"]
        self.ceil_kbps, self.ceil_until, self.ceil_s = int(m.get("ck", 0)), float(m.get("cu", 0.0)), float(m.get("cs", 0.0))

    def _rate_forget(self):
        """17/11e: khách TỰ chọn chất lượng → bỏ mức đã nhớ + trần + thời gian giữ của khách này (trên loại đường này): dò lại từ đầu.
           Trả về True nếu trước đó đang có mức nhớ."""
        had = False
        for k in (self._rate_key(), self._rate_key(any_phone=True)):
            had = _RATE_MEM.pop(k, None) is not None or had
        had = had or bool(self.ceil_kbps)
        self.ceil_kbps = 0; self.ceil_until = 0.0; self.ceil_s = 0.0
        self.hold_until = 0.0; self.hold_s = 0.0; self.last_cong = 0.0
        return had

    def _unpark(self, prev_req):
        """06/12g: app hết ĐẬU phiên (vuốt quay lại máy này) / bỏ giới hạn ô nhỏ → về mức đang chạy TRƯỚC khi đậu. Trước: kẹt 300 kbps
           (480p 15 khung, mờ + giật) rồi leo dần ≥ 45 giây / bậc, mỗi bậc bật lại bộ nén — khách vuốt qua lại giữa các máy thấy 'lag kinh khủng'."""
        pre = getattr(self, "_kbps_pre", None)
        if not prev_req or self.kbps_req or not pre: return False
        self._kbps_pre = None; k = pre[0]
        if self.q != "auto": return False
        old = self.kbps_cur
        self.kbps_cur = None if (k is None or self.kbps_cur is None) else max(int(self.kbps_cur), int(k))     # None = trần của mức chất lượng
        if self.kbps_cur != old:
            log(f"  {self.name}: hết đậu phiên → về " + (f"{self.kbps_cur} kbps" if self.kbps_cur else "mức trần") + f" như trước khi đậu (không kẹt {old} kbps)")
        return True

    def _rate_save(self, bump=0):
        """bump=1: vừa phải hạ vì nghẽn (đếm số lần → biết khách mạng yếu thường xuyên) · bump=-1: đã lên lại gần trần (mạng khoẻ) → xoá đếm.
           06/12g: app đang tự giới hạn (đậu phiên 300 kbps / ô nhỏ) → KHÔNG nhớ (không phải sức mạng của khách)."""
        if self.q != "auto" or self.kbps_cur is None or self.kbps_req: return
        now = time.time()
        if len(_RATE_MEM) > 5000:
            for k in [k for k, v in _RATE_MEM.items() if not self._mem_ok(v, now)]: _RATE_MEM.pop(k, None)
        key = self._rate_key(); n = 0 if bump < 0 else int((_RATE_MEM.get(key) or {}).get("n", 0)) + bump
        rec = {"k": int(self.kbps_cur), "until": self.hold_until, "hs": self.hold_s, "lc": self.last_cong, "t": now, "n": n,
               "ck": int(self.ceil_kbps), "cu": self.ceil_until, "cs": self.ceil_s}
        _RATE_MEM[key] = rec; _RATE_MEM[self._rate_key(any_phone=True)] = dict(rec)

    def _step_enc(self):
        return isinstance(getattr(self, "enc", None), Encoder)

    def _up_gap(self):
        return 15.0 if (SEAM_ON and not self.rtc_on and self._step_enc() and not self.is_preview) else RATE_UP_GAP

    def _may_raise(self, now):
        """Được thử tăng bitrate chưa: dưới trần, yên > _up_gap() giây, đổi mức gần nhất > _up_gap() giây, hết thời gian giữ mức sau nghẽn.
           (Mỗi lần đổi = bật lại bộ nén → đứng hình 1–3 giây; trước 11/11 là 10 giây; 01/01r5: Encoder đổi êm được trên TCP → 15 giây.)"""
        cur = self.kbps_cur or self.kbps_cap; gap = self._up_gap(); calm_s = 45.0 if gap == 15.0 else CEIL_CALM_S
        long_calm = now - self.last_cong > calm_s and now - self.calm_since > gap / 3       # 17/11e: lâu không phải hạ → hết giữ mức
        if not (cur < self.kbps_cap and self._calm(now) and now - self.rate_t > gap and (now >= self.hold_until or long_calm)): return False
        new = self._raise_to(now)
        return new >= cur * 1.15 or new >= self.kbps_cap      # 16/11: trần vừa đo còn hiệu lực mà đã sát trần → KHÔNG bật lại bộ nén vì vài %

    def _calm(self, now):
        """Đủ yên để thử tăng: không lần chậm nào trong _up_gap() giây — hoặc (17/11e, 4G hay giật lẻ) chỉ ≤ 1 lần chậm trong 90 giây gần
           đây và đã ≥ 90 giây chưa phải hạ (trước: cứ 1 lần chậm là chờ lại từ đầu → mạng giật lẻ 30 giây/lần thì không bao giờ được tăng)."""
        if now - self.calm_since > self._up_gap(): return True
        since = max(self.last_cong, self.rate_t, float(getattr(self, "t_start", now) or now))     # lần hạ / đổi mức / mở phiên gần nhất
        return now - since > 90 and sum(1 for t in self.congest if now - t <= 90) <= 1

    def _raise_to(self, now):
        cur = self.kbps_cur or self.kbps_cap; fast = self._up_gap() == 15.0
        if fast: new = min(self.kbps_cap, int(cur * 1.6) + 100)
        else: new = min(self.kbps_cap, int(cur * 1.25) + 50) if now - self.last_cong < 600 else min(self.kbps_cap, int(cur * 1.5) + 100)   # vừa nghẽn trong 10 phút → bước vừa
        if self.ceil_kbps and now < self.ceil_until and now - self.last_cong < (45.0 if fast else CEIL_CALM_S):
            new = min(new, int(self.ceil_kbps * 0.9))          # không thử lại mức vừa làm nghẽn (17/11e: yên ≥ CEIL_CALM_S giây thì thôi giữ trần)
        return new

    def _dims(self):
        maxh, fps, kbps = PRESETS[self.cur_q]
        sharp = self.cur_q in ("hd", "uhd", "2k")                            # 12/12h · #121: khách chọn Nét / Siêu nét (12/12i · #124: + Nét 2K)
        if self.a9 and A9_MAXH and not sharp: maxh = min(maxh, max(480, A9_MAXH))   # 27/11e: Android 9 nén phần mềm → hình ≤ 960
        if self.a9: kbps = min(kbps, A9_HD_KBPS)                              # 06/12k: Android 9 nén phần mềm — Siêu nét như cũ (6000)
        elif self.cur_q == "hd" and (self.phone or {}).get("real"): maxh = max(maxh, REAL_HD_MAXH)   # 06/12k: máy thật Siêu nét → 1920 (đỡ phóng to nhoè)
        elif self.cur_q == "uhd" and (self.phone or {}).get("real"): maxh, kbps = max(maxh, REAL_UHD_MAXH), max(kbps, REAL_UHD_KBPS)   # 12/12h: máy thật Siêu nét (2K)
        elif self.cur_q == "2k" and (self.phone or {}).get("real"):            # 12/12i · #124: máy thật Nét 2K — đủ điểm ảnh màn máy (tới 3200) · 20 Mbps
            maxh, kbps = max(maxh, REAL_UHD_MAXH, REAL_2K_MAXH), max(kbps, REAL_UHD_KBPS, REAL_2K_KBPS)
        if self.maxh_req: maxh = min(maxh, max(320, self.maxh_req))
        if self.fps_req: fps = max(10, min(fps, self.fps_req))
        try:
            cap = int(self.phone.get("fps") or 60)                         # không vượt FPS khách đã mua (máy ảo)
            rh = int(getattr(self, "real_hz", 0) or 0)
            if self.phone.get("real") and rh > 0:                          # 06/12j: máy thật → theo màn hình máy (60 / 90 / 120), không khoá 30.
                cap = rh if cap >= 60 else min(cap, rh)                     #   Khách TỰ hạ FPS (< 60) trong hộp Màn hình → giữ đúng số khách chọn
            fps = max(10, min(fps, cap))
        except (TypeError, ValueError): pass
        if self.kbps_req: kbps = max(300, min(20000, self.kbps_req))
        elif self.rtc_on and self.q == "auto":
            kbps = max(kbps, RTC_AUTO_MOB_KBPS if RTC_EV and rtc_mob(self) else RTC_AUTO_KBPS)   # 20/12b: 4G/5G + iPhone trần riêng · 06/12a + 14/12c: đường UDP chịu tải tốt → Tự động lên tới 12 Mbps + mở cỡ Full HD / 2K (hết mờ 592p)
            if not self.a9:
                maxh = max(maxh, REAL_UHD_MAXH if (self.phone or {}).get("real") else 1920)
        if RTC_CELL_MAX_KBPS and self.rtc_on and not self.kbps_req and RTC_EV and rtc_mob(self):
            kbps = min(kbps, RTC_CELL_MAX_KBPS)                               # 22/12b: 4G/5G — Nét / Siêu nét / Nét 2K cũng không vượt sức trạm (xem RTC_CELL_MAX_KBPS)
        self.kbps_cap = kbps
        if self.kbps_cur is None or self.kbps_cur > kbps: self.kbps_cur = kbps
        kbps = self.kbps_cur                                   # tự hạ theo mạng khách (đo bằng ACK)
        if kbps < 700: fps = min(fps, 20)
        elif kbps < 1400: fps = min(fps, 30)
        kbe = kbps / max(1.0, float(getattr(self, "fps_over", 1.0) or 1.0))   # 16/11c: Android gửi nhiều khung hơn đã xin → mỗi khung ít dữ liệu hơn
        if self.q == "auto":                                   # Tự động: mạng yếu → giảm cả độ nét
            for lim, mh, mf in AUTO_TIERS:
                if kbe < lim: maxh, fps = min(maxh, mh), min(fps, mf); break
        else:                                                  # 16/11c: Tiết kiệm / Cân bằng / Nét mà mạng kéo bitrate xuống DƯỚI mức gói
            kr = (globals().get("CELL_KEEP_RES_KBPS", 0) if getattr(self, "net", "") == "c" else 0) or globals().get("KEEP_RES_KBPS", 0)
            for lim, mh, mf in AUTO_TIERS:                     # → bớt điểm ảnh / khung theo bậc như Tự động: mỗi điểm nhiều dữ liệu hơn → hết vỡ ô
                if kbe < lim:                                  # (đo: 600 kbps 960 → 640: SSIM khi cuộn 0,84 → 0,89 · 450 kbps 0,74 → 0,87)
                    if sharp and kr and kbe >= kr: fps = min(fps, mf)   # 12/12h + 13/12b: Wi-Fi giữ nét tới 800 kbps · 4G/5G dưới 2500 kbps cho hạ cỡ hình
                    else: maxh, fps = min(maxh, mh), min(fps, mf)
                    break
        sw, sh = self.src.cw, self.src.ch
        sc = min(1.0, maxh / max(sw, sh, 1))
        ow, oh = (sw, sh) if sc >= 0.999 else (max(16, int(sw * sc) & ~7), max(16, int(sh * sc) & ~7))
        return ow, oh, fps, kbps

    def _on_au(self, gen, data, key, cfg, pts):                # luồng bộ nén → vòng chính
        if gen != self.gen or self.closed: return
        mu = self.__dict__.get("_mute")                        # 01/01r7 · #162: vừa hạ sâu và đang đổi êm → bỏ khung bộ cũ (tối đa 2 giây) cho hàng chờ rút
        if mu and mu[0] == gen:
            if time.time() < mu[1]: return
            self._mute = None
            if not key: self.wait_key = True                   # 01/01r7 · #162: hết hạn mà vẫn bộ cũ + khung P → chờ khung khoá kế tiếp khỏi vỡ hình
        t = hr_mono()
        try: self.loop.call_soon_threadsafe(self._enqueue, (gen, data, key, cfg, pts, t))
        except RuntimeError: pass

    def _dropx(self, why, n=1):
        """27/11e: đếm khung bỏ theo lý do — lag: app báo nhận chậm · q: khung chờ gửi quá lâu (nghẽn) · wk: đang chờ khung khoá ·
           full: hàng chờ đầy · cut: bộ nén gửi khung thiếu lát. Hiện ở Thông số của web / app."""
        d = self.__dict__.get("dr")
        if d is None: d = self.dr = {}
        d[why] = d.get(why, 0) + n
        if self._kcmd(): self._cbv_key()                      # 27/11f: cbvideo (06/12g: + scrcpy cbsec) → xin khung IDR ngay, khỏi đứng hình chờ / bật lại bộ nén

    def _enqueue(self, it):
        pl = self.prodlog
        if pl is not None and it[1] is not None:               # 16/11: bộ nén ra bao nhiêu (kể cả khung sẽ bị bỏ) → so với sức đường truyền
            now = time.time(); pl.append((now, len(it[1])))
            while pl and now - pl[0][0] > 6: pl.popleft()
        if it[1] is not None: self.n_in += 1
        if self.aq.qsize() > 240: self.drop += 1; self._dropx("full"); self.wait_key = True; return     # app không đọc nữa → đừng tích hình vô hạn
        self.aq.put_nowait(it)

    def _decl(self, fps, now=None):
        """05/12b: số khung/giây khai cho bộ nén scrcpy của phiên này (0 = như cũ). Không khai: máy thật, Android 9, ô xem trước."""
        if self.is_preview or self.a9 or (getattr(self, "phone", None) or {}).get("real"): return 0
        return decl_fps(self.serial, fps, now)

    def _iframe(self, fps, kbps=0, decl=0):
        """Khoảng khung khoá đưa cho scrcpy — tính bằng "giây ở 60 khung/giây" (scrcpy 2.4 đặt KEY_FRAME_RATE = 60, bộ nén đếm KHUNG).
           Android 9: SCR_IFRAME_A9 · xem trước: như cũ · còn lại: khung khoá mỗi SCR_KEY_S giây THẬT ở số khung/giây đang phát."""
        if self.is_preview: return SCR_IFRAME
        if self.a9: return SCR_IFRAME_A9
        if SCR_KEY_S <= 0 or self.kf_legacy: return SCR_IFRAME
        ks = key_base_s(self)                                                                  # 10/12aa: đường UDP / TCP + lệnh K → thưa hơn
        capk = 30.0 if ks > 5.0 else 5.0
        if decl > 0: return max(0.1, min(capk, ks * key_every(kbps)))                          # 05/12b: bộ nén đếm theo số khung KHAI → giây thật
        return max(0.1, min(capk, ks * key_every(kbps) * max(10, int(fps)) / 60.0))            # 16/11c: trần 5 (10/12aa: trần 30 khi ks > 5)

    def _start_video_scrcpy(self):
        """Hình lấy thẳng từ Android (scrcpy). Tắt bộ cũ TRƯỚC (máy ảo chỉ nên chạy 1 bộ mã hoá) rồi bật bộ mới → (rộng, cao) thật."""
        if self.closed: raise Closed()
        wait = 5.0 if self.is_preview else 10.0
        if not isinstance(self.src, ScrcpySource):
            if self.src: self.src.stop()
            self.src = None
            if not adb_ready(self.serial, wait): raise AdbGone(f"adb không thấy máy {self.serial}")   # máy tắt / Android chưa lên → khỏi chờ thêm 10–20 giây vô ích
            src = ScrcpySource(self.serial, self.phone.get("res")); src.open(); self.src = src
            if self.closed: raise Closed()
            wait = 0.0                                         # vừa hỏi adb xong → bộ scrcpy khỏi hỏi lại
        if (self.phone or {}).get("real") and not int(getattr(self, "real_hz", 0) or 0):
            self.real_hz = real_hz(self.serial)                # 06/12j: đo tần số màn hình máy thật (1 lần / 6 giờ, luồng nền)
        ow, oh, fps, kbps = self._dims()
        self.gen += 1; g = self.gen
        old_enc = self.enc
        kind = "cbv" if (self._want_cbv() and cbv_ok_for(self.serial) and ensure_cbv()) else "scrcpy"     # 27/11f
        op = getattr(old_enc, "proc", None)                   # bộ scrcpy cũ đang chạy tốt (đã ra khung, tiến trình adb còn sống) → máy thấy được, file có sẵn
        quick = (bool(self.vid_ok_t) and getattr(old_enc, "enc", "") in ("scrcpy", "cbvideo") and getattr(old_enc, "kind", "scrcpy") == kind
                 and getattr(old_enc, "frames_in", 0) > 0 and op is not None and op.poll() is None)
        self.vid_ok_t = 0.0                                    # bật lỗi → lần sau kiểm adb + file đầy đủ
        msz = _scr_max(self.src.cw, self.src.ch, max(ow, oh))       # 16/11k: cả hai cạnh hình chia hết 16
        def mk(kd, qk):
            dc = self._decl(fps) if kd != "cbv" else 0                 # 05/12b
            return ScrcpyVideo(self.serial, msz, fps, kbps, lambda d, k, c, p: self._on_au(g, d, k, c, p), lambda w, h: self._on_vsize(g, w, h),
                               iframe=self._iframe(fps, kbps, dc), quick=qk, ready_wait=wait, kind=kd, decl=dc, ov=self._ov_want())
        enc = mk(kind, quick)
        if quick and kind == "cbv": enc.oh264 = getattr(old_enc, "oh264", None)    # 27/11h: bật lại nhanh → đúng bộ nén lần trước (libcbenc đã chép vào máy hay chưa)
        self.enc = enc
        if old_enc: old_enc.stop()
        if self.closed: enc.stop(); raise Closed()
        try:
            w, h = enc.start()
        except (Closed, Deny, AdbGone):
            raise
        except Exception as e:
            if kind != "cbv" or self.closed: raise
            _CBV_BAD[self.serial] = time.time() + CBV_BAD_S           # cbvideo không chạy được ở máy này → scrcpy 30 phút, phiên này đổi ngay
            log(f"  {self.name}: cbvideo lỗi ({str(e).strip()[:160] or type(e).__name__}) → lấy hình bằng scrcpy {CBV_BAD_S // 60} phút")
            enc.stop()
            enc = mk("scrcpy", False); self.enc = enc
            w, h = enc.start()
        if self.closed: enc.stop(); raise Closed()
        self.vid_ok_t = time.time()
        self.vw, self.vh, self.fps, self.kbps = w, h, fps, kbps
        if self.ctl: self.ctl.set_view(w, h)
        return w, h

    def _on_vsize(self, gen, w, h):                            # luồng đọc hình (scrcpy) → vòng chính: máy xoay → cỡ hình mới
        def apply():
            if gen != self.gen or self.closed or (w, h) == (self.vw, self.vh): return
            self.vw, self.vh = w, h
            if self.ctl: self.ctl.set_view(w, h)
            self.wait_key = True
            self.link.send_nowait(S_SIZE, json.dumps({"w": w, "h": h}).encode())
        try: self.loop.call_soon_threadsafe(apply)
        except RuntimeError: pass

    def _seam_can(self, old=None):
        """01/01r5 · #162: đổi bộ nén không đứng hình được không (NVENC cũ đang chạy tốt trên cùng nguồn + còn chỗ card)."""
        old = self.enc if old is None else old
        if not SEAM_ON or self.is_preview or getattr(self, "closed", False) or not isinstance(old, Encoder): return False
        if not old.alive or old.proc is None or old.proc.poll() is not None: return False
        if old.enc != "nvenc" or old.src is not self.src or old.frames_in <= 0: return False
        if self.src is None or self.src.resized() or getattr(self.src, "closed", False): return False
        return NVENC.room()

    def _seam_start(self, old_enc, ow, oh, fps, kbps):
        """01/01r5 · #162: đổi bộ nén không đứng hình — bật Encoder mới song song trên cùng nguồn hình, bộ cũ vẫn gửi tới đúng khung khoá đầu
           của bộ mới rồi mới chuyển gen và tắt bộ cũ. Thành công → (ow, oh); không ra khung khoá / hết chỗ card → dọn bộ mới, trả None."""
        g = self.gen + 1
        lk = threading.Lock(); ev = threading.Event()
        st = {"sw": False, "ab": False}                                  # sw = đã chuyển sang bộ mới · ab = đã huỷ chờ

        def on_au(data, key, cfg, pts):
            if st["sw"]:
                self._on_au(g, data, key, cfg, pts)
                return
            if not (data and key): return                                 # bỏ mọi khung tới khi có khung khoá đầu
            with lk:
                if st["ab"] or self.closed: return
                if not st["sw"]:
                    sized = (ow, oh) != (self.vw, self.vh)
                    self.vw, self.vh = ow, oh
                    if self.ctl: self.ctl.set_view(ow, oh)
                    self.gen = g
                    if sized:
                        payload = json.dumps({"w": ow, "h": oh}).encode()
                        try: self.loop.call_soon_threadsafe(self.link.send_nowait, S_SIZE, payload)
                        except RuntimeError: pass
                    st["sw"] = True
                    ev.set()
            self._on_au(g, data, key, cfg, pts)

        enc = Encoder(self.src, ow, oh, fps, kbps, on_au, cpu=False)
        try:
            enc.start()
        except BaseException:
            enc.stop()
            raise
        if enc.enc != "nvenc":                                            # hết chỗ card (rơi về x264) → không dùng
            with lk:
                if not st["sw"]: st["ab"] = True
            if not st["sw"]:
                enc.stop()
                return None
        deadline = time.monotonic() + SEAM_WAIT_S
        while not ev.is_set():
            if self.closed:
                with lk: st["ab"] = True
                enc.stop()
                raise Closed()
            p = enc.proc
            if enc.enc != "nvenc" or (p is not None and p.poll() is not None):
                break
            rem = deadline - time.monotonic()
            if rem <= 0: break
            ev.wait(min(0.05, rem))
        switched = ev.is_set()
        if not switched:
            with lk:
                if st["sw"]: switched = True                              # vừa kịp chuyển đúng lúc hết giờ / huỷ → coi như thành công
                else: st["ab"] = True
        if self.closed:
            enc.stop()
            raise Closed()
        if not switched:
            enc.stop()
            return None
        self.enc = enc
        old_enc.stop()
        self.fps, self.kbps = fps, kbps
        self.n_seam += 1
        if self.closed:
            enc.stop()
            raise Closed()
        return ow, oh

    def _start_video(self, cpu=False):
        """(Bật lại) bộ quay + bộ nén. Chạy trong luồng nền; phiên đã đóng giữa chừng → dọn sạch thứ vừa tạo."""
        if video_mode() != "scrcpy" and not self.from_android and wgc_is_bad(self.name):
            self.from_android = True
            log(f"  {self.name}: cửa sổ máy này vừa quay lỗi / ra hình đen → lấy hình thẳng từ Android ngay (WGC_BAD_MIN)")
        if video_mode() == "scrcpy" or self.from_android: return self._start_video_scrcpy()
        if self.closed: raise Closed()
        if self.src is None or self.src.resized() or getattr(self.src, "closed", False):
            old = self.src
            if old: old.stop()
            src = make_source(self.name, int(self.phone.get("fps") or 30))
            self.src = src
            try:
                src.open()
            except (CaptureBlocked, WinBad, CapGone) as e:
                src.stop()
                if self.closed: raise Closed()
                if isinstance(e, CapGone):
                    # 17/11a: trước đây lỗi này đi thẳng tới khách = "OFFLINE" ngay lập tức, không ghi nhật ký, mở mãi không vào (win8)
                    if not adb_ready(self.serial, 3.0): self.src = None; raise e      # máy tắt thật / Android chưa lên → báo như cũ
                    log(f"  {self.name}: Windows đóng phiên quay cửa sổ ngay mà Android vẫn chạy → lấy hình thẳng từ Android (scrcpy, {self.serial})")
                else:
                    log(f"  {self.name}: {e} → lấy hình thẳng từ Android (scrcpy, {self.serial})")
                self.from_android = True
                if isinstance(e, (CaptureBlocked, CapGone)): wgc_mark_bad(self.name)
                try:
                    return self._start_video_scrcpy()
                except (Closed, Deny, AdbGone):                # AdbGone: máy tắt / Android chưa lên → nơi gọi quyết định (gọi bật máy, báo khách)
                    raise
                except Exception as e2:
                    log(f"  {self.name}: lấy hình thẳng từ Android cũng lỗi: {e2!r}")
                    raise Deny("OFFLINE", MSG_NOVIDEO, fix="reboot")
            except BaseException:
                self.src = None                                # nguồn hình chưa mở được → lần thử sau tạo lại từ đầu
                try: src.stop()
                except Exception: pass
                raise
            if self.closed: src.stop(); raise Closed()
        old_enc = self.enc
        ow, oh, fps, kbps = self._dims()
        if hasattr(self.src, "set_rate"): self.src.set_rate(fps)       # 28/12a: bộ vẽ MuMu chỉ lấy đúng số khung bộ nén cần
        if not cpu and self._seam_can(old_enc):
            r = self._seam_start(old_enc, ow, oh, fps, kbps)
            if r: return r
            self.wait_key = True                                           # không đổi êm được → cách cũ
        elif old_enc is not None:
            self.wait_key = True
        self.gen += 1; g = self.gen
        enc = Encoder(self.src, ow, oh, fps, kbps, lambda d, k, c, p: self._on_au(g, d, k, c, p), cpu=cpu)
        self.enc = enc
        if old_enc: old_enc.stop()
        if self.closed: enc.stop(); raise Closed()
        enc.start()
        if self.closed: enc.stop(); raise Closed()
        self.vw, self.vh, self.fps, self.kbps = ow, oh, fps, kbps
        if self.ctl: self.ctl.set_view(ow, oh)
        return ow, oh

    async def restart_video(self, size_msg=False, cpu=False):
        async with self.vlock:
            if self.closed: return
            seam0 = self.n_seam
            if cpu or not self._seam_can(): self.wait_key = True
            self.n_restart += 1; self._dims_due = 0.0
            old = (self.vw, self.vh)
            try: w, h = await asyncio.to_thread(self._start_video, cpu)
            finally: self.last_restart = time.time(); self.t_rate0 = time.time()
            seamed = self.n_seam > seam0
            if size_msg or ((w, h) != old and not seamed): self.link.send_nowait(S_SIZE, json.dumps({"w": w, "h": h}).encode())

    # ---------- vòng chính ----------
    def _wake(self):
        """Màn hình Android đang tắt → bật sáng TRƯỚC khi lấy hình (khỏi màn đen). Đang sáng thì không gửi phím (không đổi gì)."""
        rc, o, _ = adb(self.serial, "shell", "dumpsys power | grep -m1 mWakefulness=", timeout=6)
        if rc == 0 and "mWakefulness=" in o and "Awake" not in o:
            adb(self.serial, "shell", "input keyevent 224", timeout=6)
            log(f"  {self.name}: ☀ màn hình Android đang tắt → đã bật sáng trước khi mở")
        adb(self.serial, "shell", "wm dismiss-keyguard; settings put system screen_off_timeout 2147483647; svc power stayon true", timeout=8)

    async def run(self):
        old = SESSIONS.get(self.pid)
        if old and not old.closed and old.t_hello > self.t_hello:     # HELLO cũ đến muộn → không đá phiên mới hơn
            self.link.send_nowait(S_ERROR, json.dumps({"code": "BUSY", "msg": "Đang mở máy ở kết nối khác."}).encode())
            await self.link.close(); return
        SESSIONS[self.pid] = self
        _vpn_prev = float(_SEEN.get(str((self.phone or {}).get("port") or "")) or 0.0)
        mark_seen(self.phone, write=True)                    # máy có người xem → phonectl idle không cho ngủ
        if not self.is_preview and (time.time() - _vpn_prev) >= 60.0 and self.name:
            try:                                             # 02/01r5 · #173: phiên mới mở máy → báo cbvpn xoay IP theo phiên (ngầm)
                import cbvpnctl
                cbvpnctl.mo(B, self.name)
            except Exception:
                pass
        if old and old is not self: await old.kick()
        _rt = route_note("v", self.link)                     # 03/12m: sổ đường nối (thẻ máy chủ trên web admin)
        os_note(self.os)                                     # 17/12a · #205: đếm lượt mở theo OS trong logs/routes.json
        log(f"▶ {self.name} ← {self.me['uid'][:8]} ({self.link.kind}, {self.hello.get('client', '?')})" + (f" · đường {_rt}" if _rt else ""))
        if self.os != "?": log(f"  {self.name}: thiết bị os={self.os}")
        if WAKE_ON_OPEN:
            try: await asyncio.wait_for(asyncio.to_thread(self._wake), 15)
            except Exception: pass
        if not self.is_preview:
            self._silence_start_bg()                         # 05/12d: im loa TRƯỚC khi bật tiếng (cả phiên cũ không xin tiếng)
        self.ctl = Control(self.serial, self._on_clip, dfix=not self.a9)
        threading.Thread(target=self.ctl.start, daemon=True).start()
        try:
            w, h = await self._first_video()
        except Closed:
            await self.finish(); return
        except Deny as d:
            self.why = self.why or f"báo app {d.code}"
            self.link.send_nowait(S_ERROR, err_json(d.code, d.msg, **getattr(d, "extra", {}))); await self.finish(); return
        except Exception as e:                                 # không được rơi vào đây (mọi lỗi đã đổi thành Deny) — phòng hờ, vẫn báo rõ
            log("  lỗi bật hình:", repr(e))
            self.link.send_nowait(S_ERROR, err_json("OFFLINE", MSG_NOVIDEO, fix="reboot"))
            await self.finish(); return
        if self.closed: return
        self.wait_key = True
        self.link.welcomed = True
        self.t_rate0 = time.time()
        dt = time.monotonic() - self.t_hello
        if dt > 5: log(f"  {self.name}: mở máy mất {dt:.0f} giây (app được giữ kết nối trong lúc chờ)")
        wel = {"ok": True, "w": w, "h": h, "fps": self.fps, "kbps": self.kbps, "codec": "h264",
               "enc": self._enc_name(), "name": self.phone.get("name") or self.name,
               "android": str(self.phone.get("android") or ""), "q": self.q}
        if self.want_rtc and RTC_HUB.ready:
            wel["rtc"] = 1                 # 06/12a: máy chủ có đường UDP → web gửi offer qua C_RTC
            is_cell = getattr(self, "net", "") == "c"
            try: wel["ice"] = await asyncio.to_thread(client_ice_servers, is_cell)
            except Exception: pass
            if is_cell and has_cell_relay(): wel["relay"] = 1
        if not self.is_preview:
            self.ctl_tok = secrets.token_hex(16)
            CTL_SESS[self.ctl_tok] = self
            wel["ctl"] = self.ctl_tok                              # 14/12a · #144: mã mở kênh điều khiển riêng (mode="ctl") tách Touch/Ping khỏi TCP video
        if IME_WATCH and not self.is_preview: wel["ime"] = 1              # 12/12c · #112: máy chủ báo được ô nhập chữ đang chọn → app xin "imewatch"
        self._t_wel = time.time()
        self.link.send_nowait(S_WELCOME, json.dumps(wel, ensure_ascii=False).encode())
        if GFX_CHECK and not self.is_preview:                  # 28/11b: canh màn thật bị vẽ hỏng (luồng nền, tự dừng khi phiên đóng)
            threading.Thread(target=self._gfx_watch, daemon=True).start()
        aud_task = None
        if self.want_audio and not self.is_preview:            # 05/12c · H: bật luồng tiếng tách riêng (không bao giờ kéo chết luồng hình)
            aud_task = asyncio.create_task(self._audio_sender())
            threading.Thread(target=self._audio_start_bg, daemon=True).start()
        tasks = [asyncio.create_task(x) for x in (self._sender(), self._receiver(), self._monitor())]
        done, pend = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pend: t.cancel()
        if aud_task is not None: aud_task.cancel()
        for t in done:
            ex = t.exception() if not t.cancelled() else None
            if ex and not isinstance(ex, (asyncio.TimeoutError, asyncio.IncompleteReadError, ConnectionError, EOFError, OSError, ssl.SSLError, Closed)):
                log(f"  {self.name}: lỗi phiên {ex!r}")
            if not self.why: self.why = self._why(tasks.index(t), ex)
        await self.finish()

    async def _first_video(self):
        """Bật hình LẦN ĐẦU của phiên → (rộng, cao). Không bao giờ trả lỗi chung chung để app quay mãi:
           · lỗi lặt vặt (scrcpy chưa nối kịp, adb chập chờn) → thử lại tại chỗ tối đa FIRST_TRIES lần (app được giữ bằng PONG rỗng);
           · không thấy cửa sổ máy mà Android vẫn chạy → lấy hình thẳng từ Android;
           · adb KHÔNG thấy máy → boot_if_off (phonectl wake: chỉ bật máy đang TẮT) → báo khách đúng tình trạng (app PC được giữ chờ);
           · thử hết vẫn lỗi → OFFLINE + fix="reboot" (app hiện nút Khởi động lại máy)."""
        t0 = time.time(); n = 0; held = False
        while True:
            n += 1; err = None; gone = False
            try:
                async with self.vlock:
                    w, h = await asyncio.to_thread(self._start_video)
                self.last_restart = time.time()
                if n > 1: log(f"  {self.name}: bật hình được ở lần thử {n}")
                if self.kf_probe and self.kf_legacy:              # kiểu khung khoá mới lỗi, kiểu cũ chạy → máy này dùng kiểu cũ 6 giờ
                    _KF_LEGACY[self.serial] = time.time() + 6 * 3600
                    log(f"  {self.name}: bộ nén trong máy chỉ chạy với khoảng khung khoá kiểu cũ → giữ kiểu cũ 6 giờ (SCRCPY_KEY_EVERY_S)")
                return w, h
            except Closed:
                raise
            except NoWindow as e:
                err = e; gone = None                           # máy TẮT hay chỉ cửa sổ ẩn / đổi tên? → hỏi adb
            except Deny:
                raise
            except AdbGone as e:
                err = e; gone = True
            except Exception as e:
                err = e
            if self.closed or self.link.dead(): raise Closed()
            log(f"  {self.name}: lỗi bật hình (lần {n}): {str(err).strip()[:180] or type(err).__name__}")
            if gone is not True and not SELFTEST:
                alive = await asyncio.to_thread(adb_ready, self.serial, 3.0)
                if self.closed: raise Closed()
                if isinstance(err, NoWindow) and alive and not self.from_android:
                    self.from_android = True; wgc_mark_bad(self.name); n -= 1
                    log(f"  {self.name}: không thấy cửa sổ máy nhưng Android vẫn chạy → lấy hình thẳng từ Android (scrcpy, {self.serial})")
                    continue
                gone = not alive
                if alive and not await asyncio.to_thread(boot_done, self.serial):
                    gone = True                                # 16/11c: adb thấy máy nhưng Android CHƯA khởi động xong (vừa khởi động lại) → chờ như máy đang bật
            if isinstance(err, NoWindow) and SELFTEST: raise err
            if not gone:
                e_ = self.enc                                  # scrcpy lỗi với khoảng khung khoá kiểu mới → lần sau thử kiểu cũ
                if getattr(e_, "enc", "") == "scrcpy" and int(getattr(e_, "decl", 0) or 0) > 0:
                    _DECL_BAD[self.serial] = time.time() + 6 * 3600    # 05/12b: lỗi khi khai frame-rate → máy này về cách cũ 6 giờ
                elif (getattr(e_, "enc", "") == "scrcpy" and not self.kf_legacy and not self.a9
                        and abs(getattr(e_, "iframe", SCR_IFRAME) - SCR_IFRAME) > 1e-6):
                    self.kf_legacy = self.kf_probe = True
                if n < FIRST_TRIES and time.time() - t0 < FIRST_NEW_TRY_S:
                    if not self.from_android and not SELFTEST and video_mode() != "scrcpy" and getattr(e_, "enc", "") != "scrcpy":
                        self.from_android = True               # quay cửa sổ / bộ nén trên Windows lỗi mà Android vẫn chạy → lần sau lấy hình thẳng từ Android
                        log(f"  {self.name}: quay cửa sổ / nén trên Windows lỗi, Android vẫn chạy → thử lấy hình thẳng từ Android (scrcpy, {self.serial})")
                    await asyncio.sleep(min(3.0, 1.0 * n)); continue
                raise Deny("OFFLINE", MSG_NOVIDEO, fix="reboot")
            if self.phone.get("real"):                         # 28/11e: máy thật — không có giả lập để bật lại
                raise Deny("OFFLINE", "Máy thật đang mất kết nối với máy chủ (cáp USB / gỡ lỗi USB) — shop đang kiểm tra, thử lại sau ít phút.")
            rs_info = {}
            rs = await asyncio.to_thread(restarting, getattr(self, "phone", None), rs_info)
            if rs is not None:
                _note_kdl(self.name, "first_video", rs_info.get("why", ""))
            wk = ("kdl", rs) if rs is not None else await asyncio.to_thread(boot_if_off, self.phone)
            if wk[0] in ("bat", "kdl") and not held and str(self.hello.get("client") or "") == "pc":
                held = True                                    # app PC gặp lỗi là dừng → giữ kết nối tới khi máy lên rồi vào luôn
                if not await hold_for_wake(self.link, self.phone, wk): raise Closed()
                self._reserial(); n = 0; t0 = time.time(); continue
            raise Deny("OFFLINE", wake_msg(wk), **wake_extra(wk))

    def _reserial(self):
        """Máy vừa được bật lại: cổng adb có thể đổi → dùng cổng mới cho hình + điều khiển."""
        if self.phone.get("real"): return                     # máy thật: số máy không đổi
        s = f"127.0.0.1:{self.phone['port']}"
        if s == self.serial: return
        self.serial = s
        old, self.ctl = self.ctl, Control(self.serial, self._on_clip, dfix=not getattr(self, "a9", False))
        threading.Thread(target=self.ctl.start, daemon=True).start()
        if old: threading.Thread(target=old.stop, daemon=True).start()
        if self.src:
            try: self.src.stop()
            except Exception: pass
            self.src = None

    @staticmethod
    def _why(i, ex):
        """Lý do phiên đóng: i = 0 bộ gửi hình · 1 bộ nhận lệnh của app · 2 bộ canh phiên."""
        name = type(ex).__name__ if ex else ""
        if i == 0:
            if isinstance(ex, asyncio.TimeoutError): return "gửi hình kẹt quá 10 giây"
            return f"lỗi gửi hình {name}" if ex else "dừng gửi hình"
        if i == 1:
            if ex is None: return "app đóng"
            if isinstance(ex, asyncio.TimeoutError): return "15 giây app không gửi gì"
            if isinstance(ex, (asyncio.IncompleteReadError, ConnectionError, EOFError, OSError, ssl.SSLError)): return "app ngắt kết nối"
            return f"lỗi nhận {name}"
        return f"lỗi canh phiên {name}" if ex else "canh phiên dừng"

    async def _sender(self):
        while not self.closed:
            it = await self.aq.get()
            if it[0] != self.gen: continue
            if not self.aq.empty():                    # có khung chờ (vừa nghẽn): khung cũ nhất đã đợi > 150 ms → nhảy tới khung khoá mới nhất
                items = [it]
                while not self.aq.empty(): items.append(self.aq.get_nowait())
                items = [x for x in items if x[0] == self.gen]
                if not items: continue
                if hr_mono() - items[0][5] > (A9_QWAIT if self._a9slow() else (0.045 if self.rtc_on and not rtc_mob(self) else 0.15)):     # 14/12c: UDP bỏ khung chờ > 45 ms (không tích trễ 150 ms)
                    ki = max((i for i, x in enumerate(items) if x[2] and x[1] is not None), default=None)
                    if ki is None:
                        self.drop += len(items); self._dropx("q", len(items)); self.wait_key = True; self._congested(hard=True); continue
                    self.drop += ki; items = items[ki:]; self.wait_key = False
                    if ki: self._dropx("q", ki)
                for x in items: await self._consider(x)
                continue
            await self._consider(it)

    async def _consider(self, it):
        gen, data, key, cfg, pts, tp = it
        if gen != self.gen: return
        if data is None: self._dropx("cut"); self.wait_key = True; return          # mất khung → chờ khung khoá (tối đa ~1 giây), không hiện hình vỡ
        lim = 1500 if time.time() < self.key_grace else LAG_DROP_MS.get(getattr(self.link, "kind", ""), 350)
        if self.net == "c" and lim < CELL_LAG_MS: lim = CELL_LAG_MS           # 16/11: khách dùng 4G/5G (hay giật ngắn) → bớt bỏ khung oan
        if self._a9slow() and time.time() >= self.key_grace: lim = int(lim * A9_LAG_MUL)   # 27/11e: Android 9 (scrcpy) bỏ 1 khung = bật lại bộ nén → chỉ bỏ khi chậm thật
        if not self.rtc_on and self._behind_ms() > lim:        # app chậm quá ngưỡng (thẳng 0,35 s · vòng 0,7 s) → bỏ khung cho kịp (đường UDP: không dùng ACK)
            if not self.wait_key: self._congested()
            self.drop += 1; self._dropx("lag"); self.wait_key = True
            return
        if self.wait_key and not key:
            self.drop += 1; self._dropx("wk"); return
        self.wait_key = False
        await self._send_au(it)

    def _behind_ms(self):
        """Khung CŨ NHẤT app chưa báo nhận đã đi bao lâu, trừ độ trễ nền của mạng (ms). App không gửi ACK → 0."""
        if self.ack_pts is None or not self.inflight: return 0
        return max(0.0, (time.time() - self.inflight[0][2]) * 1000 - self.base_ms)

    def _rtc_vui(self, data):
        """06/12g: SPS của khung đi UDP khai "không xếp lại khung" (_au_low_delay) — chỉ đường UDP, đường TCP giữ nguyên SPS gốc."""
        out, note = _au_low_delay(data)
        if note and not self._vui_said:
            self._vui_said = True; log(f"  {self.name}: SPS hình UDP: {note}")
        return out

    async def _send_au(self, it):
        gen, data, key, cfg, pts, tp = it
        if self.rtc_sid:                                       # 06/12a: đường UDP đang mở → đưa nguyên khung sang cbrtc
            rpts = pts
            if RTC_TS_GRID:                                    # 22/12b: nhãn đều nhịp (mỗi phiên cbrtc một lưới) — đường TCP bên dưới vẫn dùng pts gốc
                tg = self.__dict__.get("_tsg")
                if tg is None or tg[0] != self.rtc_sid: tg = self._tsg = (self.rtc_sid, TsGrid())
                rpts = tg[1].put(pts)
            RTC_HUB.au(self.rtc_sid, key, rpts, self._rtc_vui(data) if (key or cfg) and RTC_VUI else data)
            if self.rtc_on:                                    # web đã nhận hình qua UDP → thôi gửi hình trên TCP (điều khiển / tiếng vẫn đi TCP)
                now_ = time.time()
                if self.t_au > 0 and now_ - self.t_au > RTC_SGAP_S: self.t_sgap = now_   # 06/12k: máy chủ ngừng gửi (màn đứng yên / bộ nén bật lại)
                self.sent += 1; self.bytes += len(data); self.t_au = now_
                self.last_vid_t = now_                       # 17/12a · #208: lúc gửi khung gần nhất (không báo kdl khi vừa có hình)
                if key: self.key_grace = time.time() + 1.0; self.last_key_sent = time.time()
                return
        # 13/12b · #142: trong tối đa RTC_TCP_WAIT_S giây chờ bắt tay UDP, chỉ gửi khung khoá đầu qua TCP (không xả 60 FPS làm dội ping TCP > 2000 ms)
        if (getattr(self, "want_rtc", False) and RTC_HUB.ready and not getattr(self, "rtc_on", False)
                and not getattr(self, "_rtc_hs_off", False) and RTC_TCP_WAIT_S > 0):
            now_hs = time.time()
            if getattr(self, "_tcp_hs_n", 0) >= 1:
                t0_hs = float(getattr(self, "_t_wel", 0.0) or getattr(self, "_tcp_hs_t", 0.0) or self.t_rate0 or now_hs)
                if now_hs - t0_hs < RTC_TCP_WAIT_S:
                    return
                self._rtc_hs_off = True
                if not key:
                    self.wait_key = True
                    if self._kcmd(): self._cbv_key(force=True)
                    return
            else:
                self._tcp_hs_n = 1; self._tcp_hs_t = now_hs
        # 14/12a · #144: chống TCP bufferbloat khi phải đi TCP/WSS trên 4G/5G — bộ đệm gửi > 32 KB thì bỏ ngay khung P (không dồn hàng giây trễ)
        if getattr(self, "net", "") == "c" and not key and not cfg:
            try:
                tr = getattr(getattr(self.link, "w", None), "transport", None)
                if tr is not None and tr.get_write_buffer_size() > 32768:
                    self.drop = getattr(self, "drop", 0) + 1
                    self.wait_key = True
                    return
            except Exception:
                pass
        await self.link.send(S_VIDEO, struct.pack(">BQ", (1 if key else 0) | (2 if cfg else 0), pts) + data, timeout=10)
        self.sent += 1; self.bytes += len(data); self.last_vid_t = time.time()
        self.inflight.append((pts, len(data), time.time()))
        if len(self.inflight) > 3000: self.inflight.popleft()
        if key: self.key_grace = time.time() + 1.0; self.last_key_sent = time.time()

    def goodput_kbps(self):
        now = time.time(); b = sum(n for t, n in self.delivered if now - t <= 2.0)
        return b * 8 / 2.0 / 1000

    def _link_est(self, now):
        """Sức đường truyền vừa thể hiện: (đỉnh, ra) kbps — đỉnh = tốc độ app NHẬN cao nhất trong các cửa sổ 1,5 giây của 5 giây gần đây
           (chỉ tính từ lúc bắt đầu mức bitrate hiện tại), ra = tốc độ bộ nén xuất 3 giây gần đây. Chưa đủ số liệu (< 2,5 giây) → None.
           đỉnh < 0,85·ra: đường truyền CHƯA TỪNG tải nổi mức đang phát (yếu thật) · đỉnh ≥ 0,97·ra: tải được, có chậm cũng chỉ là giật ngắn."""
        pl = self.prodlog
        if not pl or not self.delivered: return None
        t_from = max(self.t_rate0 + 0.3, now - 5.0)
        dv = [(t, n) for t, n in self.delivered if t >= t_from]
        if not dv or now - dv[0][0] < 2.5: return None
        wins = []
        for i in range(len(dv)):
            t_end = dv[i][0]; b = 0
            if t_end - dv[0][0] < 1.5: continue                # chỉ tính cửa sổ nằm trọn trong phần đã đo
            for j in range(i, -1, -1):
                if t_end - dv[j][0] >= 1.5: break
                b += dv[j][1]
            wins.append(b * 8 / 1.5 / 1000)
        if len(wins) < 3: return None
        wins.sort(); peak = wins[min(len(wins) - 1, int(len(wins) * 0.8))]      # mức cao thứ ~80% (1 nhịp ACK dồn không đẩy "đỉnh" lên oan)
        pr = [(t, n) for t, n in pl if now - t <= 3.0]
        span = min(3.0, max(1.0, now - max(self.t_rate0, pl[0][0])))
        prod = sum(n for _, n in pr) * 8 / span / 1000
        if peak <= 0 or prod <= 0: return None
        return peak, prod

    def _fps_watch(self):
        """16/11c: máy Android gửi NHIỀU khung hơn đã xin (bộ nén trong máy bỏ qua giới hạn khung/giây — VD máy đặt 60 FPS mà xem
           ở Tiết kiệm 30) → cùng bitrate chia cho gấp đôi số khung = mỗi khung ít dữ liệu → vỡ ô khi lướt. Đo mỗi 4 giây; vượt ≥ 35%
           2 lần liền → coi bitrate "mỗi khung" thấp tương ứng để chọn bậc độ phân giải (_dims) rồi bật lại hình 1 lần."""
        e = self.enc; now = time.time(); n = getattr(e, "frames_in", 0) or 0
        w = self._fw
        if not w or w[0] is not e: self._fw = [e, now, n, 0]; return
        if now - w[1] < 4.0: return
        got = (n - w[2]) / (now - w[1]); want = max(1, int(getattr(e, "fps", 0) or 30))
        hits = w[3] + 1 if got > want * 1.35 else 0
        self._fw = [e, now, n, hits]
        self._decl_watch(e, got, now)                          # 05/12b
        if hits >= 2 and got / want > (self.fps_over or 1.0) + 0.2:
            self.fps_over = round(min(4.0, got / want), 2)
            log(f"  {self.name}: Android gửi ~{got:.0f} khung/giây dù xin {want} (bộ nén trong máy bỏ qua giới hạn) → mỗi khung ít dữ liệu"
                f" hơn ×{self.fps_over} → chọn độ phân giải theo đó")
            self.restart_req = self.restart_req or "quality"

    def _decl_watch(self, e, got, now):
        """05/12b: bộ nén scrcpy ra `got` khung/giây (đo 4 giây). Màn đang chuyển động → nhớ cho máy này; số khai lệch số thật ≥ DECL_RATIO
           lần (và ≥ 5 khung) 3 lần liền → bật lại bộ nén 1 lần với số mới (cách nhau ≥ DECL_GAP giây — mỗi lần bật lại đứng hình ~1 giây)."""
        d = int(getattr(e, "decl", 0) or 0)
        if got < DECL_MOVE or getattr(e, "enc", "") != "scrcpy" or d <= 0 and self._decl(getattr(e, "fps", 30), now) <= 0:   # chỉ đo bộ nén TRONG máy (WGC / ffmpeg ra đều số khung)
            self._dw = 0; return
        est = decl_learn(self.serial, got, now)
        if d <= 0: self._dw = 0; return
        far = max(d, got) / max(1.0, min(d, got)) >= DECL_RATIO and abs(d - got) >= 5
        self._dw = (getattr(self, "_dw", 0) or 0) + 1 if far else 0
        new = self._decl(getattr(e, "fps", 30), now)
        if (self._dw >= DECL_HITS and new != d and abs(new - d) >= 5 and not self.restart_req
                and now - (getattr(self, "_decl_t", 0.0) or 0.0) > DECL_GAP and now - self.last_restart > 10):
            self._decl_t = now; self._dw = 0
            log(f"  {self.name}: bộ nén trong máy ra ~{got:.0f} khung/giây (trung bình {est:.0f}) nhưng đang khai {d} → khai lại {new} "
                f"(đủ bit cho mỗi khung, hết vỡ hình)")
            self.restart_req = "fps"

    def _congested(self, hard=False):
        """Mạng khách không kịp: hạ bitrate theo tốc độ app THẬT SỰ nhận được (đo bằng ACK).
           hard=True: máy chủ đẩy hình ra không kịp (nghẽn thật) → hạ ngay. Còn lại (app báo nhận chậm): chỉ hạ khi chậm LẶP LẠI
           ≥ CONG_REPEAT lần trong CONG_WIN giây kể từ lần đổi mức trước — 1–2 lần giật ngắn chỉ bỏ tới khung khoá, không bật lại bộ nén.
           16/11 — đo sức đường truyền (_link_est): CHƯA TỪNG tải nổi mức đang phát → hạ NGAY lần đầu xuống 0,85 × sức đo được (khỏi
           3 lần đứng hình mới hạ); tải dư mà vẫn chậm (giật ngắn) → rất khó hạ (hạ không giúp gì, chỉ thêm 1 lần bật lại bộ nén);
           chậm thưa nhưng dai dẳng (≥ 4 lần / 2 phút) → cũng hạ. Mức vừa làm nghẽn được nhớ làm TRẦN (xem _raise_to)."""
        now = time.time(); self.congest.append(now); self.calm_since = now
        self._aud_drop_until = now + 2.0
        if getattr(self, "aud_q", None): self.aud_q.clear()        # 05/12c · H: mạng nghẽn → bỏ tiếng trước hình
        ev20 = sum(1 for t in self.congest if now - t <= CONG_WIN and t > self.rate_t)
        ev120 = sum(1 for t in self.congest if now - t <= 120 and t > self.rate_t)
        est = self._link_est(now)
        limited = bool(est) and est[0] < 0.85 * est[1]
        proven = bool(est) and est[0] >= 0.97 * est[1]
        if limited: go = True
        elif proven: go = ev20 >= CONG_REPEAT + 2 or ev120 >= 8 or (hard and ev20 >= 2)
        else: go = hard or ev20 >= CONG_REPEAT or ev120 >= 4
        if not go: return
        if now - self.rate_t > RATE_DOWN_GAP and self.ack_t and now - self.ack_t < 3: self._lower(now, est, limited)

    def _lower(self, now, est, limited, early=False):
        """Hạ bitrate + nhớ trần + giữ mức. limited: theo sức đường truyền đo được (0,82 × đỉnh) · còn lại: theo tốc độ app nhận 2 giây gần đây."""
        gp = self.goodput_kbps(); cur = self.kbps_cur or self.kbps_cap
        if limited:                                            # 0,82 × đỉnh 5 giây; đường truyền vừa TỤT (2 giây gần đây nhận ít hơn hẳn) → theo mức vừa tụt
            new = int(max(MIN_KBPS, min(cur * 0.85, est[0] * 0.82, gp * 0.9 if gp > 50 else cur)))
        else: new = int(max(MIN_KBPS, min(cur * 0.7, gp * 0.8 if gp > 50 else cur * 0.5)))
        if new >= cur * 0.92: return False
        # trần = sức đường truyền vừa đo (yếu thật) · hoặc mức bộ nén THẬT SỰ xuất lúc nghẽn (hình đơn giản xuất ít hơn mức đặt)
        self.ceil_kbps = int(min(cur, est[0] * 0.95)) if limited else int(min(cur, est[1]) if est else cur)
        self.ceil_s = min(CEIL_MAX_S, self.ceil_s * 2) if self.ceil_s and now < self.ceil_until + 300 else CEIL_S
        self.ceil_until = now + self.ceil_s
        self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"
        hmin = 15.0 if self._up_gap() == 15.0 else RATE_HOLD_MIN
        self.hold_s = min(RATE_HOLD_MAX, self.hold_s * 2) if self.hold_s and now - self.last_cong < 180 else hmin
        self.hold_until = now + self.hold_s; self.last_cong = now; self.calm_since = now; self._rate_save(1)
        log(f"  {self.name}: mạng khách ~{(est[0] if limited else gp):.0f} kbps" + (" (đường truyền chưa tải nổi mức đang phát" + (", hạ sớm trước khi phải bỏ khung)" if early else ")") if limited else "")
            + f" → hạ còn {new} kbps (giữ ≥ {int(self.hold_s)} giây, trần {self.ceil_kbps} trong {int(self.ceil_s // 60)} phút)")
        return True

    def _early_down(self, now):
        """Hạ SỚM, không chờ tới lúc phải bỏ khung (đứng hình): đường truyền CHƯA TỪNG tải nổi mức đang phát (đỉnh nhận < 0,85 × bộ nén
           xuất, đo ≥ 2,5 giây) mà app đang chậm dần (> 0,4 giây) → hạ ngay xuống 0,82 × sức đo được. Gọi mỗi nhịp canh (0,25 giây)."""
        if self.prodlog is None or not self.ack_t or now - self.ack_t > 1.5 or now - self.rate_t <= RATE_DOWN_GAP or self.restart_req: return False
        if self._behind_ms() < 400: return False
        est = self._link_est(now)
        if not est or est[0] >= 0.85 * est[1]: return False
        return self._lower(now, est, True, early=True)

    def _on_ack(self, ack):
        now = time.time(); self.ack_pts = ack; self.ack_t = now
        self.lag_ms = int(hr_mono() * 1000 - ack / 1000)
        got = 0; last_t = None
        while self.inflight and self.inflight[0][0] <= ack:
            _, n, last_t = self.inflight.popleft(); got += n
        if got: self.delivered.append((now, got))
        while self.delivered and now - self.delivered[0][0] > 7: self.delivered.popleft()
        if last_t is not None:
            self.lat.append((now, (now - last_t) * 1000))
            while self.lat and now - self.lat[0][0] > 10: self.lat.popleft()
            self.base_ms = min(250.0, min(s for _, s in self.lat))     # trễ nền của mạng (tối đa 0,25 s — lớn hơn là đang nghẽn, không phải mạng xa)

    # ---------- 06/12a: đường UDP (WebRTC qua cbrtc) ----------
    def _rtc_msg(self, p):
        """C_RTC từ web: offer (xin mở) · on (đã thấy hình UDP → thôi gửi hình TCP) · off (UDP đứng / lỗi → về TCP) · st (số liệu phía web)."""
        j = json.loads(p.decode("utf-8", "replace") or "{}")
        t = str(j.get("t") or "")
        if t == "offer":
            sdp = str(j.get("sdp") or "")
            if not self.want_rtc or not RTC_HUB.ready or not sdp.startswith("v=0") or len(sdp) > 60000:
                self.link.send_nowait(S_RTC, json.dumps({"t": "err", "why": "máy chủ chưa bật đường UDP"}, ensure_ascii=False).encode()); return
            asyncio.ensure_future(self._rtc_offer(sdp))
        elif t == "on" and self.rtc_sid and not self.rtc_on:
            self.rtc_on = True; self.rtc_on_t = time.time(); self.rtc_n += 1
            self.inflight.clear(); self.ack_pts = None              # hình không còn đi TCP → bỏ sổ ACK (không bỏ khung oan vì "app chậm")
            # 14/12b · #145: lúc bắt tay TCP bị kìm ở RTC_INIT_KBPS (1500 kbps) để tránh dội ping → vừa lên UDP xong nhảy ngay lên mức mượt (60 FPS nét ngay, hết 12 giây đầu 15 FPS)
            if not self.is_preview and not self.kbps_req and (not self.last_cong or (RTC_STEP and (self._step_enc() if hasattr(self, "_step_enc") else Session._step_enc(self)) and time.time() - self.last_cong > 60)) and self.kbps_cap:
                boost = rtc_boost_k(self)
                cur_k = int(self.kbps_cur or 0)
                want_k = int(min(self.kbps_cap, boost))
                if cur_k > 0 and want_k >= cur_k * 1.15:
                    self.kbps_cur = want_k; self.rate_t = time.time()
                    if not self.restart_req: self.restart_req = "quality"
            log(f"  {self.name}: hình đi đường UDP ✓ (web thấy hình sau {str(j.get('ms', '?'))[:8]} ms · {str(j.get('pair', ''))[:40]})")
        elif t == "off":
            w = str(j.get('why') or '?')[:60]
            self._rtc_hs_off = True
            self._rtc_stop(f"web báo {w}", tell=False, note="park" if w.startswith("đỗ nền") else "fall")
        elif t == "st":
            j["_t"] = time.time(); self.rtc_cst = j; self.rtc_csth.append(j)

    async def _rtc_offer(self, sdp):
        if self.rtc_sid: self._rtc_stop("mở lại", tell=False, note="")
        want_vps = bool((getattr(self, "net", "") == "c" or getattr(self, "_force_vps", False)) and has_cell_relay())
        k0 = self.kbps_cur or self.kbps_cap or 0
        r = await (RTC_HUB.offer(self, sdp, k0, vps=True) if want_vps else RTC_HUB.offer(self, sdp, k0))
        if self.closed:
            if r.get("sid"): RTC_HUB.close(r["sid"])
            return
        if r.get("sid"):
            self.rtc_sid = r["sid"]; self.rtc_path = ""; self._vt_noted = False
            pdv = r.get("pd")
            if isinstance(pdv, list) and len(pdv) == 2 and not getattr(self, "_pd_said", False):
                self._pd_said = True; log(f"  {self.name}: đường UDP: bộ đệm chống giật của app ≤ {pdv[1]} ms (4G/5G hết trễ dồn ¼ giây)")
            sdp2 = r["sdp"]
            if r.get("vps"):
                log(f"  {self.name}: đường UDP 4G/5G: ưu tiên TURN VPS (né bóp QoS nhà mạng)")
            else:
                try:                                               # 06/12e: máy chủ có đường UDP qua VPS → báo thêm ứng viên VPS
                    va = await asyncio.wait_for(asyncio.to_thread(rtc_vps_addr), 3)
                    if va: sdp2 = rtc_sdp_add_vps(sdp2, va)
                except Exception: pass
            if self.closed or self.rtc_sid != r["sid"]: return
            self.link.send_nowait(S_RTC, json.dumps({"t": "answer", "sdp": sdp2}).encode())
        else:
            self._rtc_hs_off = True
            log(f"  {self.name}: đường UDP không mở được: {r.get('err', '?')}")
            self.link.send_nowait(S_RTC, json.dumps({"t": "err", "why": str(r.get("err", "?"))[:120]}, ensure_ascii=False).encode())

    def _rtc_stop(self, why, tell=True, note="fall"):
        """Về lại đường TCP: đóng phiên cbrtc, chờ khung khoá rồi gửi hình trên TCP như cũ."""
        sid, was_on = self.rtc_sid, self.rtc_on
        self.rtc_sid = 0; self.rtc_on = False; self.rtc_bad = 0; self.rtc_path = ""; self._vt_noted = False
        if sid: RTC_HUB.close(sid)
        if was_on:
            if note and not self.closed: vt_note(note)          # 10/12ab: "mở lại" không đếm · app đỗ nền → "park" (không phải UDP hỏng)
            self.wait_key = True; self.inflight.clear(); self.ack_pts = None
            if self._kcmd(): self._cbv_key(force=True)
            if note == "fall" and RTC_EV and rtc_mob(self): self._rtc_fall_mem()      # 22/12b
            cap = PRESETS.get(self.cur_q, PRESETS["bal"])[2]
            if not self.kbps_req and self.kbps_cur and self.kbps_cur > cap:      # đang ở mức chỉ đường UDP chịu được → về mức của TCP
                self.kbps_cur = cap; self.restart_req = self.restart_req or "quality"
            log(f"  {self.name}: hình về đường TCP ({why}){self._rtc_diag()}")
        if tell and not self.closed:
            self.link.send_nowait(S_RTC, json.dumps({"t": "down", "why": why}, ensure_ascii=False).encode())

    def _rtc_fall_mem(self):
        """22/12b: đường UDP vừa SẬP trên 4G/5G (đứng hình / mất gói nặng → về TCP). Đo S25U 4G 22/12: sập ở 12000, nối lại UDP là "trả lại 1660
           → 10200" (mức nhớ của lần hạ ngay trước khi sập) → 26 giây sau sập tiếp. Nay quên mức trả lại + mức "từng yên", trần = 0,75 × mức lúc
           sập (lấy mức vừa hạ nếu thấp hơn) — 3 phút sau đó leo êm dưới trần — và tính là 1 lần hạ (sập lặp lại → giữ trần thích ứng)."""
        f = self._fq_get(); now = time.time(); cur = int(self.kbps_cur or self.kbps_cap or 0)
        f.update(back=0, rd_on=False, lchk=None, okk=0, okn=0, good=0, mod=0)
        if cur <= 0: return
        if f.get("ceil") and now - float(f.get("ceil_t") or 0.0) < 60: cur = min(cur, int(f["ceil"]))
        if cur < RTC_LOW_K: return                                     # 22/12c: mức lúc sập đã thấp → sập không do bitrate (sóng / bộ nén bật lại): không ghìm trần
        c = int(max(MIN_KBPS, cur * 0.75))
        f.update(own=True, ceil=c, ceil_t=now, drop_t=now, chk=False)
        f.setdefault("cuts", collections.deque(maxlen=20)).append((now, cur, c, c))
        if not self.kbps_req and self.kbps_cur and self.kbps_cur > c:
            self.kbps_cur = c; self.rate_t = now; self.restart_req = self.restart_req or "quality"
        log(f"  {self.name}: đường UDP sập trên 4G/5G → nhớ trần {c} kbps, không trả lại mức cũ")
        if len(f["cuts"]) >= 3: self._rtc_hold(f, now)

    def _rtc_diag(self):
        """06/12g: số liệu UDP lúc về TCP (để biết vì mạng mất gói hay vì máy khách): mất gói · ước lượng băng thông · gói gửi lại ·
           xin khung khoá · khung bỏ ở hàng chờ cbrtc · app nhận bao nhiêu khung/giây, mất bao nhiêu gói/giây · loại đường."""
        rs_, cs_ = self.rtc_st or {}, self.rtc_cst or {}; out = []
        try:
            if rs_.get("loss") is not None: out.append(f"mất {round(float(rs_.get('loss') or 0) * 100)}% gói")
            if rs_.get("bwe"): out.append(f"ước lượng {int(rs_.get('bwe'))} kbps")
            hs = [x for x in self.rtc_sth if time.time() - float(x.get("_t", 0)) < 6.5]
            if hs: out.append("cbrtc gửi kbps/hàng mỗi giây " + " ".join(f"{int(x.get('kbps') or 0)}/{int(x.get('q') or 0)}" for x in hs))
            for k, lb in (("nack", "gửi lại"), ("pli", "xin khoá"), ("qdrop", "bỏ ở hàng chờ")):
                if rs_.get(k): out.append(f"{lb} {int(rs_.get(k))}")
            if cs_.get("fps") is not None: out.append(f"app {cs_.get('fps')} khung/giây, mất {cs_.get('lost', 0)} gói/giây")
            if cs_.get("pair"): out.append(str(cs_.get("pair"))[:24])
            if self.t_au > 0: out.append(f"khung cuối gửi {time.time() - self.t_au:.1f} giây trước")
            h = [x for x in self.rtc_csth if time.time() - float(x.get("_t", 0)) < 6.5 and "fr" in x]
            if h: out.append("app (gói·)khung nhận/giải mã mỗi giây " + " ".join((f"{int(x.get('pk') or 0)}·" if "pk" in x else "") + f"{int(x.get('fr') or 0)}/{int(x.get('fd') or 0)}" for x in h))
        except (TypeError, ValueError): pass
        return (" · " + " · ".join(out)) if out else ""

    def _rtc_state(self, s):
        if s in ("failed", "closed") and self.rtc_sid: self._rtc_stop(f"UDP {s}")

    def _rtc_pli(self):
        """Trình duyệt xin khung khoá (vừa nối xong / mất gói không cứu được). cbvideo: xin IDR ngay. scrcpy: khung khoá tự có mỗi ~1 giây,
           chỉ bật lại bộ nén khi đã > 2,5 giây chưa có khung khoá."""
        now = time.time()
        if self._kcmd():                                         # 06/12g: scrcpy cbsec cũng xin IDR ngay (trước: chờ / bật lại bộ nén)
            if now - float(self._kq_t or 0.0) >= RTC_PLI_GAP: self._cbv_key(force=True)      # 22/12d: khung khoá trước còn trên đường mà xin tiếp → dồn thêm vào sóng yếu → mất gói tiếp
            return
        if self.rtc_on and now - self.last_key_sent > 2.5 and now - self.last_restart > 2.5 and not self.restart_req:
            self.restart_req = "key"

    def _rtc_stats(self, j):
        """Số liệu cbrtc mỗi giây (bwe · loss · rtt · kbps · q · qdrop · pace_ms · path · dly). Tự hạ / tăng bitrate."""
        now = time.time(); j["_t"] = now; self.rtc_st = j; self.rtc_sth.append(j)
        if not self.rtc_on or self.closed or self.is_preview: return
        p = j.get("path")
        if p in ("turn", "frp", "direct"):
            self.rtc_path = p
            if not getattr(self, "_vt_noted", False):
                self._vt_noted = True; vt_note(p)
        elif "path" not in j and not getattr(self, "_vt_noted", False):
            self._vt_noted = True; vt_note("udp")
        tsrc = str(j.get("turn_src") or "")
        if p == "turn" and tsrc:
            self.rtc_turn_src = tsrc
            if tsrc == "cf":
                cf_bw_add(j.get("dbytes") or 0, getattr(self, "rtc_sid", 0), now)
        elif p != "turn":
            self.rtc_turn_src = ""
        cur = int(self.kbps_cur or self.kbps_cap or 0)
        loss = float(j.get("loss") or 0); bwe = int(j.get("bwe") or 0); sent = int(j.get("kbps") or 0)
        cs = self.rtc_cst or {}
        fresh_cs = now - float(cs.get("_t", 0)) < 2.5
        frz = fresh_cs and int(cs.get("frz") or 0) > 0
        # 13/12b · #142: phát hiện kẹt giải mã phía app (nhận ≥ 15 gói/s nhưng giải mã ≤ 2 khung/s dù RTT thấp — vd rớt gói lớn / 2K quá nặng trên 4G/5G)
        stall = fresh_cs and int(cs.get("pk") or 0) >= 15 and int(cs.get("fd") or 0) <= 2
        if (frz or stall) and now - float(getattr(self, "t_sgap", 0.0) or 0.0) < RTC_SGAP_HOLD: frz = False; stall = False   # 06/12k: màn đứng yên ≠ mạng nghẽn
        if hasattr(self, "_ov_note"): self._ov_note(now)                 # 22/12f
        if self._rtc_fast_ok(j) and self._rtc_fast(now, j, cur, loss, bwe, frz, stall): return     # 10/12a: bám trễ thật, đổi bitrate tại chỗ
        _st_ok = getattr(self, "_rtc_step_ok", None)
        if _st_ok(j) if _st_ok else ("Session" in globals() and Session._rtc_step_ok(self, j)):
            (self._rtc_step if hasattr(self, "_rtc_step") else lambda *a: Session._rtc_step(self, *a))(now, j, cur, loss, frz, stall)
            (self._rtc_escalate if hasattr(self, "_rtc_escalate") else lambda *a: Session._rtc_escalate(self, *a))(j, loss, stall)
            return                                                       # 01/01r5 · #162
        bloat = self._rtt_bloat(now, j.get("rtt"))                       # 06/12k: 4G/5G không mất gói mà hàng chờ trạm dồn → trễ tăng dần
        bad = loss >= RTC_LOSS_BAD or frz or bloat > 0 or (bwe > 0 and sent >= cur * 0.5 and bwe < cur * 0.6)
        if stall: bad = True
        if hasattr(self, "_rtc_escalate"): self._rtc_escalate(j, loss, stall)
        elif "Session" in globals(): Session._rtc_escalate(self, j, loss, stall)
        self.rtc_bad = self.rtc_bad + 1 if bad else 0
        if bad: self.congest.append(now); self.calm_since = now
        if self.rtc_bad >= 3 and now - self.rate_t > RATE_DOWN_GAP and not self.restart_req and cur:
            new = int(max(MIN_KBPS, min(cur * 0.75, bwe * 0.85 if bwe > 0 else cur * 0.75)))
            if new < cur * 0.92:
                self.ceil_kbps = cur; self.ceil_s = CEIL_S; self.ceil_until = now + CEIL_S
                self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; self.rtc_bad = 0
                self.hold_s = RATE_HOLD_MIN; self.hold_until = now + self.hold_s; self.last_cong = now; self._rate_save(1)
                if bloat > 0: self._rtt_h.clear()                    # 06/12k: mốc RTT tính lại sau khi hạ — ping 4G/5G chỉ "nhảy" (không phải hàng chờ do ta) thì không hạ mãi
                log(f"  {self.name}: đường UDP mất {loss * 100:.0f}% · ước lượng {bwe} kbps" + (" · web đứng hình" if frz else "")
                    + (f" · trễ dồn +{bloat} ms" if bloat > 0 else "") + f" → hạ còn {new} kbps")
            return
        # vừa lên UDP mà đang ở mức khởi đầu thấp (đường vòng Cloudflare bắt đầu nhẹ) → đường UDP khoẻ thì tăng 1 lần ngay, khỏi chờ 45 giây
        if (not self.rtc_boost and self.q == "auto" and now - self.rtc_on_t >= 5 and loss < 0.02 and not bad and not self.restart_req
                and now - self.rate_t > 5 and cur < self.kbps_cap and bwe >= cur * 1.3):
            new = int(min(self.kbps_cap, max(cur, min(RTC_START_KBPS, max(bwe * 0.75, cur * 1.6)))))   # UDP có NACK + GCC: dám lên nhanh, nghẽn thì 3 giây là hạ
            self.rtc_boost = True
            if new >= cur * 1.2:
                self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"
                log(f"  {self.name}: đường UDP khoẻ (ước lượng {bwe} kbps, mất {loss * 100:.1f}%) → tăng ngay {cur} → {new} kbps")

    def _rtc_escalate(self, j, loss, stall=False):
        # 14/12a · #144: Auto-Relay Escalation — kể cả khi Client (iPhone Safari / Chrome 4G) không gửi net="c", nếu đang P2P (direct)
        # mà bị RTT > 120 ms hoặc mất gói ≥ 4% liên tục 3 giây → tự gửi S_RTC "reice" chuyển nóng sang Relay (TURN VPS / Cloudflare 1.1.1.1 / TURNS 443)
        if (globals().get("RTC_AUTO_ESCALATE", True) and getattr(self, "rtc_path", "") == "direct"
                and not getattr(self, "_rtc_esc", False) and not getattr(self, "_force_vps", False) and has_cell_relay()):
            rtt_v = float(j.get("rtt") or 0)
            p2p_bad = (rtt_v > 120) or (loss >= 0.04) or stall
            self._p2p_bad = (getattr(self, "_p2p_bad", 0) + 1) if p2p_bad else 0
            if self._p2p_bad >= 3:
                self._rtc_esc = True; self._force_vps = True; self._p2p_bad = 0
                try: ice_c = client_ice_servers(for_cell=True)
                except Exception: ice_c = []
                log(f"  {self.name}: đường P2P bị bóp / ping cao ({int(rtt_v)} ms, mất {loss * 100:.0f}%) → tự chuyển nóng sang Relay 4G/5G")
                self.link.send_nowait(S_RTC, json.dumps({"t": "reice", "why": "4g_qos", "relay": True, "ice": ice_c}).encode())

    def _rtc_step_ok(self, j=None):
        """01/01r5 · #162: dùng bộ điều nấc lớn cho đường UDP khi bộ nén là Encoder (NVENC / x264 qua ffmpeg)."""
        j = self.rtc_st if j is None else j
        return (RTC_STEP and self.rtc_on and not self.is_preview and isinstance(j, dict) and "loss" in j
                and (self._step_enc() if hasattr(self, "_step_enc") else Session._step_enc(self)))

    def _rtc_step(self, now, j, cur, loss, frz, stall=False):
        """01/01r5 · #162: bộ điều cho bộ nén phải BẬT LẠI mới đổi được bitrate (NVENC / x264 qua ffmpeg — cloud phone MuMu). Mỗi giây 1 lần; ít lần đổi, mỗi lần một nấc lớn.
           HẠ chỉ khi có bằng chứng (trễ dồn / mất gói thật / app kẹt giải mã), không vì riêng ước lượng GCC; nghẽn nặng thì hạ 1 lần theo số kbps app nhận được (hoặc BWE).
           Mất gói mà không trễ dồn: hạ thử 1 nấc, 5 giây sau vẫn mất y như cũ → rớt do sóng, hạ không giúp gì → trả mức, 5 phút không hạ vì mức rớt đó nữa.
           NÂNG: yên 4 giây → về mức trước khi nghẽn (vừa nghẽn nặng xong thì bước về đầu chỉ gấp 2 để thử, êm rồi mới về hẳn), rồi dò lên từng nấc (RTC_STEP_K, RTC_STEP_GOOD giây yên).
           01/01r8: nghẽn nặng mà app báo số kbps thật nhận → nhớ đó là SỨC ĐƯỜNG (cm): giữ 90 % mức đó, dò vượt từng nhịp, dò được mới về mức cũ.
           Nâng mà nghẽn trong 12 giây → lùi thấp hơn mức cũ một chút cho hàng chờ rút hết rồi về đúng mức cũ; lần dò sau chờ lâu hơn + bước nhỏ hơn, nhiều nhất 60 giây là dò lại."""
        f = self._fq_get(); g = self.__dict__.get("_gq")
        if g is None:
            g = self._gq = {"good": 0, "bad": 0, "fail": 0, "back": 0, "sure": False, "exp": False, "up_t": 0.0, "up_from": 0, "ceil": 0, "ceil_t": 0.0,
                            "cx": 0, "n2": 0, "lc": None, "nz": 0.0, "nz_u": 0.0, "lb": 0.0, "th": RTC_LOSS_BAD}
        mob = rtc_mob(self)
        try: r = int(j.get("rtt") or 0)
        except (TypeError, ValueError): r = 0
        h = f["h"]
        if 0 < r < 5000: h.append((now, r))
        while h and now - h[0][0] > RTC_RTT_WIN: h.popleft()
        d = (r - min(x[1] for x in h)) if (0 < r < 5000 and len(h) >= 3) else 0
        ls, busy, used = rtc_ev(self, now, j, loss)
        if not busy: d = min(d, 24)
        if frz and d < 40 and ls < 0.02: frz = False                     # màn đứng yên / app khựng mà mạng sạch → hạ không giúp gì
        cap = int(self.kbps_cap or 0); lc = g["lc"]
        if lc and now - lc[0] >= 5:                                       # đã hạ vì mất gói 5 giây trước
            g["lc"] = None
            if ls >= 0.6 * lc[1] and ls < 0.30 and d < 40 and not stall:  # vẫn mất y như cũ, không trễ dồn → do sóng, không phải do mình gửi nhiều
                g["nz"] = max(ls, lc[1]); g["nz_u"] = now + 300
                if cur < lc[2] and not self.restart_req:
                    new = int(min(lc[2], cap or lc[2])); g.update(back=0, up_t=0.0, bad=0, good=0)
                    self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; self._rate_save(-1 if new >= cap * 0.9 else 0)
                    log(f"  {self.name}: đường UDP hạ rồi vẫn mất {ls * 100:.0f}% gói mà không trễ dồn → rớt do sóng, trả lại {cur} → {new} kbps (nấc lớn)")
                    return
        if now < g["nz_u"] and d < 40 and ls <= min(0.30, max(0.10, 1.6 * g["nz"])): ls = 0.0      # mức rớt quen của sóng này: không hạ, vẫn cho nâng
        if g["lc"] and 0.02 <= ls < 0.20 and d < 40 and not stall and not frz:      # đang chờ xem hạ có bớt mất gói không → chưa hạ chồng
            g["good"] = g["bad"] = 0; self.calm_since = now
            return
        sev = d >= RTC_Q_SEV or ls >= 0.20
        qm = RTC_Q_MOD_MOB if mob else RTC_Q_MOD
        if not g["up_t"]: g["lb"] = g["lb"] * 0.7 + ls * 0.3              # mức mất gói nền khi không vừa nâng
        bad = sev or stall or frz or d >= qm or ls >= (g["th"] if g["up_t"] else RTC_LOSS_BAD)
        g["bad"] = g["bad"] + 1 if bad else 0
        if bad: g["good"] = 0; self.calm_since = now
        elif d < 45 and ls < 0.02: g["good"] += 1
        elif d < 45 and ls < min(0.07, g["lb"] * 1.5 + 0.01): g["good"] += 0.5      # rớt lẻ đều đều như nền: vẫn cho nâng, chờ gấp đôi
        if g["up_t"] and not bad and now - g["up_t"] >= 12:               # nâng rồi chạy yên 12 giây → nâng được thật
            g["up_t"] = 0.0
            if g["exp"]: g["fail"] //= 2
        if g["ceil"] and cur >= g["ceil"] * 0.97 and g["good"] >= 6 and used: g["ceil"] = 0; g["fail"] = 0      # qua được mức từng nghẽn → mạng đã khoẻ lại, leo nhanh
        if self.restart_req or not cur: return
        gap = now - self.rate_t; sent = int(j.get("kbps") or 0)
        bwe = int(j.get("bwe") or 0); cs = getattr(self, "rtc_cst", None) or {}; rx = 0      # rx = kbps app vừa THẬT SỰ nhận = sức đường khi hàng chờ đang dồn
        if now - float(cs.get("_t") or 0) < 2.5:
            try: rx = max(0, int(cs.get("kb") or 0))
            except (TypeError, ValueError): rx = 0
        hole = 0 < rx < sent * 0.6 and ls >= 0.20                                            # 01/01r7 · #162: app chỉ nhận chưa tới 60 % số đã gửi + mất gói thật (RTT lúc này thường chưa kịp báo)
        # 01/01r8 · #162: nhớ SỨC ĐƯỜNG đo được lúc nghẽn nặng (cm = kbps app thật nhận khi đường đã đầy) → hạ 1 lần còn 60 % cho hàng chờ rút, yên 2 giây về 90 %,
        #   rồi mới dò vượt (RTC_STEP_CN giây / lần, × RTC_STEP_CK). Dò được thật (app nhận quá mức cũ) → quên cm, về mức trước khi nghẽn.
        cm = g.get("cm", 0)
        if cm and now - g["cm_t"] > 120: cm = g["cm"] = 0
        if cm and cur > cm * 1.15 and g["good"] >= 4 and used and (not rx or rx > cm * 1.08):
            cm = g["cm"] = 0; g["cf"] = max(0, g.get("cf", 0) - 1); g["fail"] //= 2; g["ceil"] = 0; g["up_t"] = 0.0
            if g.get("top", 0) > cur * 1.05 and now - g.get("top_t", 0) < 600: g["back"] = int(g["top"]); g["sure"] = False; g["n2"] = 1
        deep = (d >= RTC_Q_SEV or hole) and sent >= cur * 0.4 and not stall                  # nghẽn nặng có bằng chứng → hạ 1 lần cho dưới hẳn sức đường
        vua = bool(g["up_t"]) and now - g["up_t"] < 12                                       # vừa nâng / vừa dò
        sp = g.get("sp", 0); g["sp"] = sent
        g["tn"] = g.get("tn", 0) + 1 if rx and rx < 0.6 * min(sent, sp) and sent >= cur * 0.4 else 0      # 2 giây liền app nhận chưa tới 60 % số đã gửi → đang nghẽn, khỏi chờ RTT / mất gói báo về
        g["tq"] = g.get("tq", 0) + 1 if cm and vua and cur > cm * 1.05 and rx >= 250 and sent > rx * 1.12 and rx < cm * 1.1 else 0      # dò vượt mà app vẫn chỉ nhận bằng mức cũ → dò hỏng, lùi sớm
        if (g["tn"] >= 2 or g["tq"] >= 2) and gap >= 2: deep = sev = True
        if deep and rx >= 250 and cur <= rx * 0.8 and gap < 6: return                        # đã hạ dưới hẳn sức đường, hàng chờ đang rút → không hạ chồng
        if (sev and gap >= (2 if deep and 0 < rx < cur * 0.7 else 3)) or (g["bad"] >= 3 and gap >= 4):
            tgt = cur * (0.5 if sev else 0.65)
            if ls >= 0.05 and sent >= cur * 0.4: tgt = max(cur * 0.3, min(tgt, sent * (1.0 - ls) * 0.9))
            if deep:
                if rx >= 250:                                             # 01/01r8 · #162: biết sức đường → xuống hẳn 60 % sức đường
                    tgt = min(cur * 0.5, rx * 0.6)
                    if not cm: g["top"] = max(int(g["up_from"]) if vua else int(cur), int(g["back"])); g["top_t"] = now
                    if vua: g["cf"] = min(4, g.get("cf", 0) + 1)          # dò hỏng → lần dò sau chờ lâu hơn
                    cm = g["cm"] = int(rx); g["cm_t"] = now
                else:
                    est = rx * 0.85 if rx else bwe * 0.9
                    if est > 0: tgt = min(tgt, max(cur * 0.2, est))
            elif d >= qm and rx and sent >= cur * 0.4: tgt = max(cur * 0.5, min(cur * 0.85, rx * 0.85))      # biết sức đường → hạ vừa đủ
            over = bool(g["up_t"]) and now - g["up_t"] < 12
            if over:                                                      # vừa nâng đã nghẽn
                g["fail"] = min(4, g["fail"] + 1); g["ceil"] = int(cur); g["ceil_t"] = now; g["back"] = 0
                g["cx"] = int(max(rx * 1.1, cur * 0.4)) if rx and d >= qm else 0
                if g["exp"]:                                              # đang dò mức mới → mức cũ vẫn đúng: lùi sâu hơn 1 chút cho hàng chờ rút, 4 giây sau về lại mức cũ
                    g["back"] = int(g["up_from"] * (0.85 if g["lb"] >= 0.02 else 1.0)); g["sure"] = True
                    if not (deep and rx >= 250): tgt = min(g["up_from"] * 0.8, max(tgt, g["up_from"] * (0.4 if deep else 0.6)))
            new = int(max(MIN_KBPS, tgt))
            if new < cur * 0.92:
                if not over: g["back"] = max(int(g["back"]), int(cur)); g["sure"] = False; g["n2"] = 1 if sev else 0
                g["lc"] = (now, ls, int(cur)) if (ls >= RTC_LOSS_BAD and d < 40 and not stall and not over) else None
                g["up_t"] = 0.0; g["bad"] = 0
                f["drop_t"] = now; self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; self.rtc_bad = 0
                if deep:                                                  # 01/01r7 · #162: nghẽn nặng + đổi êm được → tạm ngắt gửi luồng cũ (tối đa 2 giây) trong lúc bật bộ nén mới
                    sc = getattr(self, "_seam_can", None)
                    try:
                        if callable(sc) and sc(getattr(self, "enc", None)): self._mute = (self.gen, now + 2.0)
                    except Exception: pass
                self.last_cong = now; self.congest.append(now); self._rate_save(1); vt_note("cut")
                why = f"trễ dồn +{d} ms" if d >= qm else (f"mất {ls * 100:.0f}% gói" if ls >= 0.04 else ("đường hẹp lại" if deep else ("app không giải mã được" if stall else "app đứng hình")))
                rxs = f" (app nhận được ~{rx} kbps)" if rx > 0 else ""
                log(f"  {self.name}: đường UDP {why} → hạ {cur} → {new} kbps{rxs} (nấc lớn)")
            return
        rec = g["back"] > cur * 1.05                                      # đang trên đường về mức đã chạy được
        need = 4 if rec else RTC_STEP_GOOD[min(g["fail"], len(RTC_STEP_GOOD) - 1)]
        duoi = bool(cm) and cur < cm * 0.75                               # 01/01r8 · #162: đang dưới sức đường đo được → yên 2 giây là về 90 % sức đường
        if cm:
            need = 2 if duoi else RTC_STEP_CN[min(g.get("cf", 0), len(RTC_STEP_CN) - 1)]
            hr = [x[1] for x in h if x[0] > self.rate_t + 2]              # ping từ lúc giữ mức này; vừa tụt hẳn → đường vừa đổi / rộng lại: dò ngay
            if not duoi and len(hr) >= 7 and max(hr[-2:]) <= min(0.6 * sorted(hr[:-2])[(len(hr) - 2) // 2], sorted(hr[:-2])[(len(hr) - 2) // 2] - 12): need = 2
        if not cap or cur >= cap * 0.97 or g["good"] < need or gap < need: return
        if mob and d >= RTC_UP_D_MOB: return                              # hàng chờ trạm đang dồn → chưa nâng
        if duoi: new = cm * 0.9
        elif cm: new = cur * RTC_STEP_CK[min(g.get("cf", 0), len(RTC_STEP_CK) - 1)]
        elif rec: new = min(g["back"] * (1.0 if g["sure"] else 0.85), cur * (2 if g["n2"] and not g["sure"] else 4)); g["n2"] = 0
        else:
            new = cur * RTC_STEP_K[min(g["fail"], len(RTC_STEP_K) - 1)] + 100
            if g["ceil"] and now - g["ceil_t"] < min(60, 15 * (1 + g["fail"])): new = min(new, (cur * g["ceil"]) ** 0.5, g["cx"] or 1e9)      # mới nghẽn ở mức đó: chỉ dò tới giữa chừng
            elif used and new > cap * 0.85: new = cap
        if not used: new = min(new, max(cur, rtc_boost_k(self)))         # màn đứng yên: chưa biết đường chịu nổi không → không vượt mức lúc vào UDP
        new = int(min(cap, new))
        if new < cur * (1.05 if rec or cm or new == cap else 1.2):
            if rec: g["back"] = 0
            return
        g["exp"] = (not duoi) if cm else not (rec and g["sure"])
        if rec and new >= g["back"] * 0.8: g["back"] = 0
        g["up_from"] = int(cur); g["up_t"] = now; g["good"] = 0; g["lc"] = None
        g["th"] = min(RTC_LOSS_BAD, max(0.04, g["lb"] * 2 + 0.02))         # vừa nâng mà mất gói tăng hẳn so với nền → coi là nâng quá tay
        self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"
        self._rate_save(-1 if new >= cap * 0.9 else 0)
        log(f"  {self.name}: đường UDP yên (trễ dồn {d} ms, mất {ls * 100:.1f}%) → nâng {cur} → {new} kbps (nấc lớn)")

    def _rtc_fast_ok(self, j=None):
        """10/12a: dùng bộ điều nhanh của đường UDP khi: bật (STREAM_RTC_FAST), cbrtc báo được số liệu Receiver Report (có "loss" — cbrtc cũ không
           có), bộ nén đổi bitrate tại chỗ được (scrcpy cbsec / cbvideo báo "CBCMD on")."""
        j = self.rtc_st if j is None else j
        return (RTC_FAST and self.rtc_on and isinstance(j, dict) and "loss" in j and isinstance(getattr(self, "enc", None), ScrcpyVideo)
                and bool(getattr(self.enc, "cmd_ok", False)))

    def _fq_get(self):
        f = self.__dict__.get("_fq")
        if f is None:
            f = self._fq = {"h": collections.deque(maxlen=90), "mod": 0, "good": 0, "drop_t": 0.0, "drop_d": 0, "chk": False, "ceil": 0, "ceil_t": 0.0,
                            "cuts": collections.deque(maxlen=20), "hold_c": 0, "hold_u": 0.0, "up_t": 0.0}   # 10/12ac: (lúc, mức lúc hạ, mức sau hạ) mỗi lần hạ · trần giữ · giữ tới lúc · lần dò chậm gần nhất
        return f

    def _rtc_cong(self, j):
        """10/12aa: cbrtc báo nghẽn sớm R_CONG (GCC theo trễ ~100 ms hoặc hàng đệm đầy) → hạ bitrate ngay tại chỗ bằng lệnh B."""
        if not RTC_CONG or not self.rtc_on or self.closed or self.is_preview or not isinstance(j, dict): return
        if not self._rtc_fast_ok(): return
        now = time.time(); cur = int(self.kbps_cur or self.kbps_cap or 0)
        if self.restart_req or not cur: return
        f = self._fq_get()
        if now - f["drop_t"] < RTC_CONG_GAP or now - self.rate_t < RTC_CONG_GAP: return
        why = str(j.get("why") or "gcc")
        if why == "pli" and now - float(f.get("pli_t") or 0.0) < RTC_PLI_CONG_GAP: return
        try: dly = int(j.get("dly") or 0); sent = int(j.get("sent") or 0)
        except (TypeError, ValueError): return
        if RTC_EV:                                                        # 20/12b: gần như không gửi gì mà "nghẽn" = sóng tự trễ · vừa hạ thì chờ hàng chờ rút đã
            if why != "q" and 0 < sent < min(600, cur * 0.25): return
            if why == "pli" and now < float(f.get("noisy_u") or 0.0): return
            if why == "pli" and f.get("rd_on") and now - float(f.get("rd_t") or 0.0) < 6: return      # 20/12g: xin khung khoá vì vừa mất sóng thoáng qua, không phải nghẽn
            if rtc_mob(self) and now - f["drop_t"] < 2.5: return
        # 14/12b: khi GCC theo trễ vẫn báo dư băng thông (dly > cur) mà có bão PLI → hạ vừa (×0,78) thay vì ×0,65 liên hoàn về 180 kbps
        if why == "pli":
            tgt = cur * (0.78 if dly > cur else 0.65)
            f["pli_t"] = now
        else:
            tgt = cur * (0.7 if why == "q" else 0.8)
            if dly > 0: tgt = min(tgt, dly * 0.9)
        if RTC_EV and why == "gcc" and dly > 0 and sent >= cur * 0.4: tgt = min(tgt, dly * 0.75)     # 20/12b: hạ dưới sức tải cho hàng chờ trạm rút hẳn rồi trả lại ngay
        new = int(max(MIN_KBPS, cur * (0.35 if RTC_EV else 0.5), tgt))
        if new >= cur * 0.95: return
        cap_k = rtc_capk(f, now, cur, sent, dly)
        f.update(mod=0, good=0, ceil=cap_k, ceil_t=now, drop_t=now, drop_d=max(0, int(f.get("d") or 0)) + (200 if RTC_EV else 0), chk=False, lchk=None)
        self.ceil_kbps = cur; self.ceil_s = CEIL_S; self.ceil_until = now + 60.0
        self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; self.rtc_bad = 0
        self.last_cong = now; self.congest.append(now); self._rate_save(1)
        if why == "pli" and getattr(self, "net", "") == "c":
            self._dims_due = min(float(getattr(self, "_dims_due", 0.0) or 1e18), now + 3.0)
        vt_note("cong"); f.setdefault("cuts", collections.deque(maxlen=20)).append((now, cur, new, cap_k))     # 10/12ac: nhớ lần hạ (giữ trần thích ứng)
        wtxt = "khách xin khung khoá liên tục (mất gói / khó giải mã)" if why == "pli" else ("hàng đệm cbrtc đầy" if why == "q" else "trễ tăng")
        log(f"  {self.name}: đường UDP — GCC báo nghẽn ({wtxt}"
            + (f" · ước lượng theo trễ {dly} kbps" if dly > 0 else "") + (f" · đang gửi {sent} kbps" if sent > 0 else "")
            + f") → hạ ngay {cur} → {new} kbps (tại chỗ)")
        if len(f["cuts"]) >= 3: self._rtc_hold(f, now)                    # 10/12ac: < 3 lần hạ → như cũ

    def _rtc_hold(self, f, now):
        """10/12ac: GIỮ TRẦN THÍCH ỨNG (xem RTC_HOLD) — gọi ngay sau mỗi lần hạ của đường UDP (_rtc_fast / _rtc_cong). k = số lần hạ trong
           CEIL_S giây, chỉ đếm lần mà mức đã TĂNG lại kể từ lần hạ trước (hạ dồn trong 1 cú nghẽn = 1 lần) ≥ 3 → giữ trần = max(MIN_KBPS,
           0,9 × trung vị các mức lúc hạ trong CEIL_S giây) trong min(RATE_HOLD_MAX, 60 × 2^(k−2)) giây; đang giữ mà hạ tiếp → gia hạn
           (không rút ngắn). Nhật ký + vt_note("hold") chỉ lúc BẮT ĐẦU giữ. True = vừa bắt đầu một đợt giữ."""
        if not RTC_HOLD: return False
        lv = []; k = 0; prev = None
        for c in f.get("cuts", ()):
            t, cur, new = (tuple(c) + (0,))[:3]                            # (lúc, mức lúc hạ, mức sau hạ[, 20/12b: sức tải đo được lúc hạ])
            if now - t <= CEIL_S:
                lv.append(int(c[3] if len(c) > 3 and c[3] else cur))
                if prev is None or cur > prev: k += 1                      # mức đã tăng lại từ lần hạ trước → lần hạ mới (răng cưa)
            prev = new
        if k < 3: return False
        lv.sort(); n = len(lv)
        med = lv[n // 2] if n % 2 else (lv[n // 2 - 1] + lv[n // 2]) / 2
        hc = max(MIN_KBPS, int(0.9 * med)); hs = int(min(RATE_HOLD_MAX, 60 * 2 ** (k - 2)))
        hu = float(f.get("hold_u") or 0.0); first = now >= hu
        f["hold_c"] = hc; f["hold_u"] = max(hu, now + hs)
        if first:
            vt_note("hold")
            log(f"  {self.name}: đường UDP chập chờn ({k} lần hạ / {int(CEIL_S // 60)} phút) → giữ trần {hc} kbps trong {hs} giây")
        return first

    def _rtc_fast(self, now, j, cur, loss, bwe, frz, stall=False):
        """10/12a: bộ điều nhanh của đường UDP (xem RTC_FAST). Mỗi giây 1 lần (số liệu cbrtc). True = đã xử lý (bỏ luật cũ).
           10/12ac: hạ lặp lại (≥ 3 lần / CEIL_S giây) → giữ trần rồi dò chậm (xem RTC_HOLD, _rtc_hold)."""
        f = self._fq_get()
        try: r = int(j.get("rtt") or 0)
        except (TypeError, ValueError): r = 0
        h = f["h"]
        if 0 < r < 5000: h.append((now, r))
        while h and now - h[0][0] > RTC_RTT_WIN: h.popleft()
        d = (r - min(x[1] for x in h)) if (0 < r < 5000 and len(h) >= 3) else 0
        if f["chk"] and now - f["drop_t"] >= 5:
            f["chk"] = False
            if 0 < r < 5000 and d >= 0.75 * f["drop_d"]:                  # hạ rồi mà trễ không bớt → ping nền đổi, không phải hàng chờ do mình
                h.clear(); h.append((now, r)); d = 0
                log(f"  {self.name}: đường UDP — đã hạ mà ping vẫn ~{r} ms → ping nền của mạng đổi, lấy mức này làm nền")
        mob = RTC_EV and rtc_mob(self); busy = used = True; noisy = 0.0; qm = RTC_Q_MOD
        if RTC_EV:                                                        # 20/12b: lọc số liệu thiếu bằng chứng (xem RTC_EV)
            ls0 = loss; loss, busy, used = rtc_ev(self, now, j, loss)
            if mob:                                                       # 20/12g: sổ các giây đường chở SẠCH bao nhiêu kbps (2 phút)
                pv = f.setdefault("pv", collections.deque(maxlen=200))
                if busy and d < 40 and loss < 0.02 and ls0 < 0.02 and not stall: pv.append((now, int(j.get("kbps") or 0)))
                while pv and now - pv[0][0] > 120: pv.popleft()
                if ls0 < 0.02: f["cls"] = now
            qm = RTC_Q_MOD_MOB if mob else RTC_Q_MOD
            if not busy: d = min(d, 24)                                   # gần như không gửi gì: ping cao là do sóng / máy khách, không phải hàng chờ do mình
            lc = f.get("lchk")
            if lc and now - lc[0] >= 4.5:                                 # đã hạ vì mất gói: 4,5 giây sau vẫn mất y như cũ, không trễ dồn → rớt do sóng → trả mức
                f["lchk"] = None
                if loss >= 0.6 * lc[1] and d < 40 and loss < 0.25:
                    f["noisy"] = max(loss, lc[1]); f["noisy_u"] = now + 600
                    if cur < lc[2] and not self.restart_req:
                        self.kbps_cur = int(min(lc[2], self.kbps_cap or lc[2])); self.rate_t = now; self.restart_req = "quality"; f["ceil"] = 0; f["back"] = 0
                        if f.get("cuts"): f["cuts"].pop()
                        log(f"  {self.name}: đường UDP — hạ rồi vẫn mất {loss * 100:.0f}% gói mà không trễ dồn → rớt do sóng, trả lại {cur} → {self.kbps_cur} kbps")
                        return True
            f["d"] = d
            if f.get("rd_on") and now - float(f.get("rd_t") or 0.0) > 15: f["rd_on"] = False; f["back"] = 0
            if (f.get("back") and not f.get("lchk") and now - f["drop_t"] >= 2 and d < 40 and loss < 0.05 and not stall and not self.restart_req
                    and (not f.get("rd_on") or (ls0 < 0.05 and (float(f.get("nn") or 0) >= 20 or now - f["drop_t"] >= 4)))):      # 20/12g: mất sóng hẳn thì báo cáo cũng mất → chờ số liệu mới
                f["rd_on"] = False
                bk = int(min(f["back"], self.kbps_cap or f["back"], f["hold_c"] if now < float(f.get("hold_u") or 0.0) and f.get("hold_c") else f["back"])); f["back"] = 0
                if bk > cur * 1.08:                            # hàng chờ trạm đã rút → về thẳng 85 % sức tải đo được, khỏi leo lại từ đáy 15–20 giây
                    self.kbps_cur = bk; self.rate_t = now; self.restart_req = "quality"; f["good"] = 0
                    log(f"  {self.name}: đường UDP — hàng chờ đã rút (trễ dồn {d} ms) → trả lại {cur} → {bk} kbps")
                    return True
            if used and d < 40 and loss < 0.02:
                f["okn"] = f.get("okn", 0) + 1 if f.get("okl") == cur else 1; f["okl"] = cur
                if f["okn"] >= 3 and cur >= float(f.get("okk") or 0.0): f["okk"] = cur
            if now < float(f.get("noisy_u") or 0.0):
                noisy = float(f.get("noisy") or 0.0)
                if loss <= min(0.20, max(0.10, 1.8 * noisy)) and d < 40: loss = 0.0  # mức rớt quen thuộc của sóng này: không hạ, vẫn cho leo
            f["thin"] = f.get("thin", 0) + 1 if mob and 0.01 <= loss < 0.05 and d < 40 else 0
            if frz and d < 40 and loss < 0.02: frz = False                # app khựng mà mạng sạch → hạ bitrate không giúp gì
        if mob and stall and RTC_RS_CUT > 0 and d < 40 and loss < 0.05:        # 22/12e: 4G/5G kẹt giải mã mà không trễ dồn = sóng (xem RTC_RS_CUT)
            rs = f.setdefault("rs", collections.deque(maxlen=8)); same = bool(rs) and now - rs[-1] <= RTC_RS_SAME
            if same: rs[-1] = now
            else: rs.append(now); f["rs_t0"] = now
            if sum(1 for t in rs if now - t <= RTC_RS_WIN) < RTC_RS_MAX and now - float(f.get("rs_t0") or now) <= RTC_RS_LONG:
                if self._kcmd() and now - float(getattr(self, "_kq_t", 0.0) or 0.0) >= RTC_PLI_GAP: self._cbv_key(force=True)
                f["good"] = 0; f["mod"] = 0; self.calm_since = now
                if not same and cur > MIN_KBPS and not self.restart_req:
                    new = int(max(MIN_KBPS, cur * (1.0 - RTC_RS_CUT)))
                    f["drop_t"] = now; f["drop_d"] = d; self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"
                    log(f"  {self.name}: đường UDP app kẹt giải mã mà không trễ dồn (sóng chập chờn) → xin khung khoá, hạ nhẹ {cur} → {new} kbps (không ghìm)")
                return True
        sev = d >= RTC_Q_SEV or loss >= 0.15 or stall
        mod = d >= qm or loss >= 0.05 or frz
        f["mod"] = f["mod"] + 1 if mod else 0
        if sev or mod: f["good"] = 0; self.calm_since = now
        thin = RTC_EV and f.get("thin", 0) >= 5
        if thin: f["mod"] = max(f["mod"], 2)
        elif sev or mod: pass
        elif d < (45 if mob else 25) and loss < 0.01: f["good"] += 1
        if f["drop_t"] and now - f["drop_t"] < 3.5 and d < f["drop_d"] + 100 and loss < 0.3 and not stall:     # vừa hạ: chờ hàng chờ trạm rút (RTT báo trễ ~1 giây)
            sev = False; f["mod"] = 0                                     #   → không hạ chồng lần 2 (đo: 3354 → 1362 → 681 kbps oan)
        if self.restart_req or not cur: return True
        gap = now - self.rate_t
        if (sev and gap >= 1.5) or (f["mod"] >= 2 and gap >= 2):
            tgt = cur * (0.5 if sev else 0.7)
            sent = int(j.get("kbps") or 0)
            lo = RTC_EV and mob and loss >= 0.05 and d < qm and not stall             # 20/12d: mất gói mà không trễ dồn → ước lượng GCC tự tụt theo tỉ lệ mất (về 100 kbps), không phải sức đường
            if lo and sent >= cur * 0.4: tgt = max(cur * 0.35, min(tgt, sent * (1.0 - loss) * 0.95))      #   → tính theo lượng hình THẬT SỰ tới nơi
            elif lo: pass
            elif thin and not sev: tgt = cur * 0.8                          # 20/12b: hạ nhẹ để thử (mất lẻ do sóng → 4,5 giây sau trả lại)
            elif bwe > 0 and not stall and (not RTC_EV or sent >= cur * 0.4): tgt = max(cur * (0.35 if RTC_EV else 0.4), min(tgt, bwe * (0.75 if RTC_EV else 0.85)))   # 20/12b: màn đứng yên thì ước lượng GCC vô nghĩa
            new = int(max(MIN_KBPS, tgt))
            on = bool(f.get("rd_on")) and now - float(f.get("rd_t") or 0.0) < 6      # 20/12g: vẫn đang trong chính lần mất sóng đó
            if lo and d < 40 and (on or rtc_rad(f, now, loss)):
                new = int(max(MIN_KBPS, cur * 0.5, min(cur, 600)))
                if not on: f["rd_t"] = now; f["rd_on"] = True; f["back"] = cur; f.setdefault("rd", collections.deque(maxlen=8)).append(now)
                f.update(mod=0, good=0, thin=0, lchk=None, drop_d=d, chk=False)
                if new < cur * 0.95:
                    f["drop_t"] = now; self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; vt_note("cut")
                    log(f"  {self.name}: đường UDP mất sóng thoáng qua (rớt {loss * 100:.0f}% gói, trước đó chạy yên) → tạm hạ {cur} → {new} kbps, không ghìm")
                return True
            if lo:                                                        # 20/12e: rớt THEO ĐỢT (hạ rồi êm, vài giây sau lại rớt): mức đã ≤ 60 % mà vẫn rớt, không lần nào trễ dồn → do sóng, không phải nghẽn
                lq = f.setdefault("lo", collections.deque(maxlen=6)); lq.append((now, cur)); w = [x[1] for x in lq if now - x[0] < 90]
                cl = sorted((x[1] for x in f.get("pv", ()) if now - x[0] < 30 and x[0] > f["drop_t"]), reverse=True)
                qt = float(f.get("cls") or 0.0) <= f["drop_t"] or (len(cl) >= 2 and loss < 1.0 - cl[1] / max(1, int(f.get("smx") or 0)) + 0.04)      # 20/12g: rớt liền một mạch từ lần hạ trước, hoặc đúng cỡ quá tải giải thích được → là nghẽn thật, đừng vọt lên
                if len(w) >= 3 and cur <= max(w) * 0.6 and float(f.get("noisy_u") or 0.0) < now and not qt:
                    f["noisy"] = min(0.25, max(loss, 0.12)); f["noisy_u"] = now + 300; f["mod"] = 0; lq.clear(); f["lchk"] = None
                    self.kbps_cur = int(min(max(w) * 0.8, self.kbps_cap or 10 ** 9)); self.rate_t = now; self.restart_req = "quality"; f["ceil"] = 0; f["back"] = 0; f["nf"] = 0; f["own"] = False; f["cuts"].clear()
                    log(f"  {self.name}: đường UDP — rớt gói theo đợt dù đã hạ, không trễ dồn → do sóng, trả lại {cur} → {self.kbps_cur} kbps")
                    return True
            elif f.get("lo"): f["lo"].clear()
            if new < cur * 0.95:
                cap_k = rtc_capk(f, now, cur, sent, 0 if lo else bwe, loss)
                f.update(mod=0, good=0, thin=0, ceil=cap_k, ceil_t=now, drop_t=now, drop_d=d, chk=d >= qm,
                         lchk=(now, loss, cur) if RTC_EV and d < 40 and 0.01 <= loss < 0.25 and not stall else None)
                self.ceil_kbps = cur; self.ceil_s = CEIL_S; self.ceil_until = now + 60.0
                self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"; self.rtc_bad = 0
                self.last_cong = now; self.congest.append(now); self._rate_save(1)
                if stall and getattr(self, "net", "") == "c":
                    self._dims_due = min(float(getattr(self, "_dims_due", 0.0) or 1e18), now + 3.0)
                vt_note("cut"); f.setdefault("cuts", collections.deque(maxlen=20)).append((now, cur, new, cap_k))     # 10/12ac: nhớ lần hạ (giữ trần thích ứng)
                reason = "app nhận gói nhưng không giải mã được" if stall else (f"trễ dồn +{d} ms" if d >= qm else f"mất {loss * 100:.0f}% gói" if loss >= 0.05 else "app đứng hình")
                log(f"  {self.name}: đường UDP {reason}"
                    + (f" · ước lượng {bwe} kbps" if bwe > 0 else "") + f" → hạ ngay {cur} → {new} kbps (tại chỗ)")
                if len(f["cuts"]) >= 3: self._rtc_hold(f, now)            # 10/12ac: < 3 lần hạ → như cũ
            return True
        cap = int(self.kbps_cap or 0)
        step, every = (1.25, 3.0) if self.net == "c" else (1.35, 2.5)
        ct = [c[0] for c in f.get("cuts", ()) if now - c[0] < 180]; rep = bool(f.get("own") and now - f["ceil_t"] < 180) or (len(ct) >= 2 and ct[-1] - ct[0] > 8)      # 20/12b: do mình leo quá tay / nghẽn LẶP LẠI (không phải sóng sụt 1 lần)
        kc = int(f["ceil"] or 0) if RTC_EV and f["ceil"] and rep else 0                          # … → sức tải đo được lúc nghẽn, nhớ 3 phút
        esc = int(f.get("esc") or 0); low = False
        if mob:
            if kc and float(f.get("okk") or 0.0) > max(kc * 1.4, RTC_LOW_K):                        # 20/12c: đã chạy yên vượt hẳn mức từng nghẽn → số đo đó hết đúng (sóng khoẻ lại) → quên
                kc = 0; f["ceil"] = 0; f["own"] = False; f["nf"] = 0; f["cuts"].clear()
            low = bool(f["ceil"]) and cur < RTC_LOW_K and (kc or f["ceil"]) < RTC_LOW_K                     # sóng từng sập sâu: thử lại mức thấp gần như không tốn gì → hồi thật nhanh
            step, every = ((1.15, 1.25, 1.4, 1.6)[min(esc, 3)] if f.get("nf") else (1.2, 1.4, 1.6, 1.6)[min(esc, 3)], 2.0) if low else (1.3, 3.0) if kc and cur < kc * 0.75 else (max(1.12, (1.06, 1.06, 1.15, 1.3, 1.3)[min(esc, 4)]), 4.0) if kc else (1.25, 3.0)   # dưới xa mức từng chịu được → hồi nhanh · gần mức đó → leo êm, yên thì nhanh dần
        # 14/12b: thoát sớm chế độ giữ trần / dò chậm 5 phút nếu đường đã yên tuyệt đối ≥ 15 giây liên tục (0% mất, trễ dồn < 15 ms)
        if (d < 45 and loss < 0.01) if mob else (d < 15 and loss < 0.005):
            f["clean_s"] = int(f.get("clean_s") or 0) + 1
            if mob and f.get("hold_u") and (now >= f["hold_u"] or f["clean_s"] >= (5 if int(f.get("hold_c") or 0) < RTC_LOW_K else 20)): f["hold_u"] = 0.0     # 20/12c: sóng đã khoẻ lại → thôi ghìm
            if f["clean_s"] >= 15 and float(f.get("hold_u") or 0.0) > 0 and now >= float(f.get("hold_u") or 0.0):
                f["hold_u"] = 0.0
        else:
            f["clean_s"] = 0
        if cap and cur < cap and f["good"] >= every and gap >= every and now - f["drop_t"] >= (min(60, 5 + 8 * int(f.get("nf") or 0)) if low else 8):
            new = int(min(cap, cur * step + 50))
            if mob and f["ceil"] and now - f["ceil_t"] < 180 and new > f["ceil"] * 0.9 and not (f.get("okl") == cur and f.get("okn", 0) >= 2): new = max(cur, int(f["ceil"] * 0.85))    # 20/12c: chưa chạy yên thật ở mức này (màn đứng yên) → không leo mù
            if low: pass
            elif f["ceil"] and now - f["ceil_t"] < (60 if mob and rep else 15 if mob else 20): new = int(min(new, max(cur, f["ceil"] * (0.9 if mob else 0.95))))
            elif mob and kc and new > kc * 0.9: new = min(new, max(int(cur * (1.06, 1.06, 1.15, 1.3, 1.3)[min(esc, 4)]), int(kc * 0.9)))     # 20/12b: gần mức từng nghẽn → nhích 6 % rồi nhanh dần
            if mob and (d >= RTC_UP_D_MOB or loss >= 0.01): new = cur        # 22/12b: hàng chờ trạm vừa bắt đầu dồn → KHÔNG leo (S25U 4G 22/12: leo lúc trễ dồn 26 ms → 2 giây sau sập)
            elif mob and d >= 10: new = min(new, int(cur * 1.1))           # trễ đang nhích lên → leo nhẹ tay
            if RTC_EV and not used: new = min(new, max(cur, int(min(rtc_boost_k(self), (kc or f["ceil"]) * 0.9 if low and now - f["drop_t"] < 60 else 1800 if low else kc * 0.85 if kc else 10 ** 9))))   # chưa dùng tới mức hiện tại → không leo mù
            hu = float(f.get("hold_u") or 0.0); probe = False
            if now < hu: new = min(new, int(f.get("hold_c") or new))       # 10/12ac: đang giữ trần (đường lên chập chờn) → không vượt
            elif hu and now - hu < 300:                                      # 10/12ac: hết giữ chưa quá 5 phút → dò chậm: +5% mỗi 20 giây (mốc riêng up_t)
                probe = True
                new = min(new, int(cur * 1.05)) if now - float(f.get("up_t") or 0.0) >= 20 else cur
            if new >= cur * 1.04:
                f["good"] = 0; self.kbps_cur = new; self.rate_t = now; self.restart_req = "quality"
                if probe: f["up_t"] = now
                f["esc"] = esc + 1 if (kc or low) and new > (kc or f["ceil"]) * 0.9 else esc
                f["up_at"] = now                                          # 20/12b: lúc leo gần nhất
                if new >= cap * 0.9: self._rate_save(-1)
                log(f"  {self.name}: đường UDP yên (trễ dồn {d} ms, mất {loss * 100:.1f}%) → tăng {cur} → {new} kbps" + (" · dò chậm" if probe else ""))
        return True

    def _rtt_bloat(self, now, rtt):
        """06/12k: RTT đường UDP (cbrtc · RTCP) vượt mức thấp nhất RTC_RTT_WIN giây qua ≥ RTC_BLOAT_MS → số ms dồn (0 = bình thường).
           4G/5G: trạm có hàng chờ rất sâu — gửi quá sức thì KHÔNG mất gói mà khung tới muộn dần (trễ thao tác 0,3–1 giây) → phải hạ theo RTT."""
        h = self.__dict__.get("_rtt_h")
        if h is None: h = self._rtt_h = collections.deque(maxlen=90)
        try: r = int(rtt or 0)
        except (TypeError, ValueError): r = 0
        if r <= 0 or r > 5000: return 0
        h.append((now, r))
        while h and now - h[0][0] > RTC_RTT_WIN: h.popleft()
        if len(h) < 4: return 0
        m = min(x[1] for x in h)
        return (r - m) if r - m >= RTC_BLOAT_MS else 0

    def _rtc_raise_ok(self, now):
        """Đường UDP: chỉ tăng bitrate khi ước lượng băng thông đủ chỗ (≥ 1,25 × mức mới) và gần như không mất gói."""
        if not self.rtc_on: return True
        st = self.rtc_st or {}
        if self._rtc_fast_ok(st): return False                     # 10/12a: bộ điều nhanh tự tăng từng bậc theo trễ thật
        _st_ok = getattr(self, "_rtc_step_ok", None)
        if (_st_ok(st) if _st_ok else ("Session" in globals() and Session._rtc_step_ok(self, st))): return False     # 01/01r5 · #162: bộ điều nấc lớn tự nâng
        if now - float(st.get("_t", 0)) > 3: return False
        bwe = int(st.get("bwe") or 0)
        return float(st.get("loss") or 0) < 0.02 and (bwe <= 0 or bwe >= 1.25 * self._raise_to(now))

    def _rtc_input(self, body):
        """Thao tác đi kênh "in" (UDP): cùng định dạng khung WebSocket [u8 loại][dữ liệu]. Chỉ nhận loại thao tác (RTC_INPUT)."""
        if not body or self.closed or not self.ctl: return
        t = body[0]
        if t not in RTC_INPUT: return
        self.rtc_in_n += 1
        try: self._input(t, body[1:])
        except (ValueError, TypeError, struct.error, json.JSONDecodeError, AttributeError): pass

    # ---------- 12/12c · #112: ô nhập chữ trong máy đang được chọn → web / app tự bật bàn phím ----------
    def _ime_kick(self, delay):
        """Hẹn đọc trạng thái ô nhập chữ sau `delay` giây. Chạm liên tục (game) → hẹn lùi lại, chỉ đọc 1 lần sau cú chạm CUỐI."""
        if not (IME_WATCH and self.ime_w) or self.closed: return
        self.ime_n += 1; self.ime_rep = 1
        self.ime_due = time.time() + delay
        th = self.ime_th
        if th is None or not th.is_alive():
            self.ime_th = threading.Thread(target=self._ime_loop, name="ime", daemon=True); self.ime_th.start()
        self.ime_ev.set()

    def _ime_loop(self):
        idle = 0
        while not self.closed and self.ime_w:
            due = self.ime_due
            if not due:
                if self.ime_ev.wait(10.0): self.ime_ev.clear(); idle = 0
                else:
                    idle += 1
                    if idle >= 30: return                          # 5 phút không chạm → thôi luồng (cú chạm sau tự bật lại)
                continue
            wait = due - time.time()
            if wait > 0:
                if self.ime_ev.wait(min(wait, 1.0)): self.ime_ev.clear()
                continue
            n = self.ime_n; self.ime_due = 0.0
            st = ime_probe(self.serial)
            if st is None or self.closed: continue
            on, it, sq = (tuple(st) + ("",))[:3]
            if not on and self.ime_rep > 0 and not self.ime_due:      # chưa thấy ô chữ: trang web / app chọn ô chậm → đọc lại 1 lần
                self.ime_rep -= 1; self.ime_due = time.time() + 0.7
            body = json.dumps({"ime": 1 if on else 0, "it": int(it), "n": n, "sq": str(sq or "")}).encode()
            try: self.loop.call_soon_threadsafe(self._ime_send, body)
            except RuntimeError: return                               # vòng chính đã đóng

    def _ime_send(self, body):
        if self.closed: return
        try: self.link.send_nowait(S_IME, body)
        except Exception: pass

    def _input(self, t, p):
        """Thao tác của khách (chạm / phím / chữ / cuộn / lệnh / bộ nhớ tạm) → máy. Dùng chung cho TCP / WebSocket và kênh "in" của đường UDP."""
        c = self.ctl
        if t == C_TOUCH and len(p) >= 6:
            a, ptr, x, y = struct.unpack(">BBHH", p[:6]); c.touch(a, ptr, x, y)
            if a == 0 and isinstance(getattr(self, "src", None), NemuSource): self.src.mark_touch()      # 28/12f: đo chạm → khung đổi trong máy chủ (admin)
            if a == 1 and self.ime_w: self._ime_kick(IME_DELAY)       # 12/12c · #112: nhấc tay → xem có ô nhập chữ vừa được chọn không
        elif t == C_KEY and len(p) >= 9:
            a, code, meta = struct.unpack(">BII", p[:9])
            if IM_LOA and code in VOL_KEYCODES:
                if not getattr(self, "_vol_blk_logged", False):
                    self._vol_blk_logged = True
                    log(f"  {self.name}: chặn phím âm lượng (mã {code}) vào máy (STREAM_IM_LOA)")
            else:
                c.key(1 if a else 0, code, meta)
                if a and self.ime_w and code in (4, 61, 66, 111, 160): self._ime_kick(IME_DELAY + 0.05)   # Back · Tab · Enter · Esc: ô chữ có thể vừa đổi
        elif t == C_TEXT:
            c.text(p.decode("utf-8", "replace"))
        elif t == C_SCROLL and len(p) >= 8:
            x, y, h, v = struct.unpack(">HHhh", p[:8]); c.scroll(x, y, h, v)
        elif t == C_CMD:
            jc = json.loads(p.decode() or "{}"); cmd = str(jc.get("cmd") or "")
            if IM_LOA and cmd in VOL_CMDS:
                if not getattr(self, "_vol_blk_logged", False):
                    self._vol_blk_logged = True
                    log(f"  {self.name}: chặn lệnh âm lượng ({cmd}) vào máy (STREAM_IM_LOA)")
            elif cmd == "imewatch":                                    # 12/12c · #112: app khách xin báo ô nhập chữ (web iPhone / Android …)
                self.ime_w = bool(IME_WATCH and jc.get("on", 1))
                if self.ime_w: self._ime_kick(0.05)
            elif cmd in KEYCODE:
                c.press(KEYCODE[cmd])
                if self.ime_w: self._ime_kick(0.6)                     # Back / Home / đa nhiệm → ô chữ thường mất chọn
            elif cmd == "rotate": c.rotate(jc.get("to"))
            elif cmd == "notif": c.notif()
            elif cmd == "getclip" and hasattr(c, "get_clip"): c.get_clip()
        elif t == C_CLIP and len(p) >= 1:
            c.clip_set(p[1:].decode("utf-8", "replace"), bool(p[0]))

    async def _receiver(self):
        while not self.closed:
            try:
                t, p = await asyncio.wait_for(self.link.recv(), 15)
            except asyncio.TimeoutError:
                if time.time() - self.last_rx <= 15:        # 17/12a · #205: kênh ctl vẫn nhận PING/chạm → phiên còn sống, không cắt oan
                    continue
                raise
            self.last_rx = time.time()
            try:
                if t in RTC_INPUT:
                    self._input(t, p)
                elif t == C_ACK and len(p) >= 8:
                    if not self.rtc_on: self._on_ack(struct.unpack(">Q", p[:8])[0])     # đường UDP: hình không đi TCP → ACK cũ bỏ qua
                elif t == C_PING:
                    self.link.send_nowait(S_PONG, p[:8])
                elif t == C_RTC:
                    self._rtc_msg(p)
                elif t == C_KEYFRAME:                       # 22/12d: lệnh K tại chỗ; bộ nén không hiểu K / xin mãi không có → bật lại như cũ
                    self._ask_key()
                elif t == C_QUALITY:
                    j = json.loads(p.decode() or "{}")
                    old_q = self.q; prev_req = self.kbps_req
                    if q_pick(j):                               # 12/12h · #121: + Siêu nét (uhd) của điện thoại ({q:"hd", uhd:1})
                        self.q = q_pick(j); self.cur_q = "bal" if self.q == "auto" else self.q
                    self.fps_req = int(j.get("fps") or self.fps_req or 0); self.kbps_req = int(j.get("kbps") or 0)
                    try:                                        # 12/12i · #124: web / app đổi sang / ra khỏi Nét 2K giữa chừng → trần cạnh dài mới (HELLO cũ ≤ 1920)
                        mh = int(j.get("maxh") or 0)
                        if mh > 0: self.maxh_req = mh
                    except (TypeError, ValueError): pass
                    if self.kbps_req and not prev_req: self._kbps_pre = (self.kbps_cur,)     # 06/12g: app ĐẬU phiên (10 khung · 300 kbps) / ô nhỏ → nhớ mức đang chạy
                    self.kbps_cur = self._kbps_start(); self.restart_req = "quality"
                    if "fps" not in j or self.q != old_q:        # 17/11e: khách TỰ chọn chất lượng (không phải app tự xin 30 khung) → dò lại từ đầu
                        if self._rate_forget(): log(f"  {self.name}: khách tự chọn chất lượng → bỏ mức mạng yếu đã nhớ, dò lại từ đầu")
                    else:
                        self.ceil_kbps = 0; self._rate_load()    # app tự xin 30 khung (máy khách giải mã không kịp) → giữ mức đã dò
                    self._unpark(prev_req)
                elif t == C_AUDIO_CTL and len(p) >= 1:      # 05/12c · H: khách tắt/bật tiếng phía mình (máy chủ giữ bắt tiếng để loa máy im)
                    self.audio_on = bool(p[0])
                    if not self.audio_on: self.aud_q.clear()
                elif t == C_BYE:
                    return
            except (ValueError, TypeError, struct.error, json.JSONDecodeError, AttributeError):
                pass

    async def _monitor(self):
        t_stat = time.time(); s0 = b0 = 0; i0 = self.n_in; a0 = getattr(self, "aud_sent", 0)
        while not self.closed:
            await asyncio.sleep(0.25)
            if self.closed: return                             # 06/12h: phiên vừa đóng (bị đá / app đóng) trong lúc chờ → bộ nén do CHÍNH ta tắt, đừng xét "bộ nén chết"
            if time.time() - self.last_rx > 15: self.why = self.why or "15 giây app không gửi gì"; return
            try:
                if time.time() - self.t_auth >= REAUTH_S:
                    self.t_auth = time.time()
                    d = await asyncio.to_thread(recheck, self.pid, self.me)
                    if d:
                        log(f"  {self.name}: hết quyền ({d.code}) → ngắt phiên của {str(self.me.get('uid'))[:8]}")
                        raise d
                if self.phone.get("real"):                       # 05/12 · B1: cpapi /display đổi FPS máy thật → mở lại luồng hình theo FPS mới
                    try:
                        if os.path.isfile(REAL_FPS_F) and os.path.getmtime(REAL_FPS_F) > self._rfps_t:
                            j_rf = json.load(open(REAL_FPS_F, encoding="utf-8"))
                            rec_rf = j_rf.get(str(self.pid)) if isinstance(j_rf, dict) else None
                            if isinstance(rec_rf, dict) and float(rec_rf.get("t") or 0) > self._rfps_t:
                                self._rfps_t = float(rec_rf.get("t") or time.time())
                                new_fps = int(rec_rf.get("fps") or 0)
                                if new_fps >= 10 and new_fps != int(self.phone.get("fps") or 0):
                                    self.phone["fps"] = new_fps
                                    self.restart_req = "quality"
                                    log(f"  {self.name}: máy thật đổi FPS → {new_fps} FPS, mở lại luồng hình")
                    except Exception:
                        pass
                if self.src and (self.src.resized() or getattr(self.src, "closed", False)):
                    if self.src.resized():
                        await asyncio.sleep(0.35)               # chờ cửa sổ xoay xong
                        log(f"  {self.name}: xoay màn hình → phát lại")
                    else: log(f"  {self.name}: cửa sổ máy đóng/mở lại → quay lại")
                    await self.restart_video(size_msg=True); continue
                if isinstance(self.src, (WindowSource, NemuSource)):   # cửa sổ / bộ vẽ MuMu ngừng ra hình giữa chừng → app thấy hình đứng → lấy hình từ Android
                    if self.src.n != self._wn: self._wn, self._wn_t = self.src.n, time.time()
                    elif time.time() - self._wn_t > 5 and time.time() - self.last_restart > 5:
                        log(f"  {self.name}: cửa sổ giả lập ngừng ra hình 5 giây → lấy hình thẳng từ Android (scrcpy)")
                        self.from_android = True; self._wn = -1; wgc_mark_bad(self.name)
                        await self.restart_video(size_msg=True); continue
                if self.enc and self.enc.failed_early() and self.enc.enc == "nvenc":
                    log(f"  {self.name}: card NVIDIA không nén được → CPU x264")
                    _nvenc_broken["until"] = time.time() + 120
                    await self.restart_video(cpu=True); continue
                if (self.enc and self.enc.proc and self.enc.proc.poll() is not None and time.time() - self.last_restart > 3
                        and not getattr(self.enc, "stopped", False)):   # 06/12h: bộ nén do ta tắt (đóng phiên / bật lại) không phải "chết"
                    if self._cbv() and (self.sent == 0 or getattr(self.enc, "frames_in", 0) == 0):
                        _CBV_BAD[self.serial] = time.time() + CBV_BAD_S       # 27/11f: cbvideo thoát khi chưa ra hình → máy này dùng scrcpy 30 phút
                        log(f"  {self.name}: cbvideo dừng khi chưa ra hình → lấy hình bằng scrcpy {CBV_BAD_S // 60} phút")
                        await self.restart_video(); continue
                    if self._cbv() and getattr(self.enc, "cmd_ok", False) and time.time() - float(getattr(self.enc, "t_cmd", 0.0) or 0.0) < CMD_DIE_S:
                        cbv_b_strike(self.serial)                                     # 06/12i: cbvideo bản có B dừng ngay sau lệnh → 2 lần / 30 phút thôi gửi B
                        await self.restart_video(); continue
                    if self.sent == 0 and getattr(self.enc, "enc", "") == "scrcpy" and getattr(self.enc, "cmdjar", False):
                        cmd_strike(self.serial, "dừng khi chưa ra khung")                # 06/12g: thử bản gốc trước khi đổi cách khác · 06/12h: 2 lần / 30 phút mới gạt
                        await self.restart_video(); continue
                    if getattr(self.enc, "cmdjar", False) and time.time() - float(getattr(self.enc, "t_cmd", 0.0) or 0.0) < CMD_DIE_S:
                        cmd_strike(self.serial, "bộ nén dừng ngay sau lệnh đổi bitrate / khung khoá")     # 06/12g: không chịu lệnh → scrcpy gốc 6 giờ · 06/12h: 2 lần / 30 phút mới gạt
                        await self.restart_video(); continue
                    if self.sent == 0 and getattr(self.enc, "enc", "") == "scrcpy":
                        if int(getattr(self.enc, "decl", 0) or 0) > 0:
                            _DECL_BAD[self.serial] = time.time() + 6 * 3600     # 05/12b: khai frame-rate mà scrcpy dừng khi chưa ra khung → cách cũ 6 giờ
                            log(f"  {self.name}: scrcpy dừng khi chưa ra khung (đang khai {self.enc.decl} khung/giây) → máy này về cách cũ 6 giờ rồi bật lại")
                        elif (not self.kf_legacy and not self.a9 and not self.is_preview
                                and abs(getattr(self.enc, "iframe", SCR_IFRAME) - SCR_IFRAME) > 1e-6):
                            self.kf_legacy = True; _KF_LEGACY[self.serial] = time.time() + 6 * 3600     # có thể bộ nén không nhận khoảng khung khoá kiểu mới
                            log(f"  {self.name}: scrcpy dừng khi chưa ra khung nào → máy này dùng lại khoảng khung khoá kiểu cũ 6 giờ rồi bật lại")
                        else:
                            self.dead += 1                      # Android không xuất được hình (VD MEmu Android 12 màn 0x0) → đừng bật lại mãi
                        if self.dead >= 3:
                            log(f"  {self.name}: Android không xuất được hình (scrcpy lỗi {self.dead} lần, 0 khung) → báo app")
                            raise Deny("OFFLINE", "Màn hình Android của máy này đang lỗi (máy chủ không lấy được hình). Bấm “Khởi động lại máy” để sửa — vẫn lỗi thì báo hỗ trợ.", fix="reboot")
                    log(f"  {self.name}: bộ nén dừng → bật lại"); await self.restart_video(); continue
                kw = 0.0 if self.is_preview else (KEY_WAIT_S_A9 if self.a9 else KEY_WAIT_S)
                if not getattr(self, "wait_key", False): self._wk_t = 0.0
                elif not self._wk_t:
                    self._wk_t = time.time()
                    if self._kcmd(): self._cbv_key()                     # 27/11f: chờ khung khoá (bỏ khung / xoay / mạng) → xin IDR ngay
                elif self._kcmd():
                    wt = time.time() - self._wk_t
                    if wt > CBV_KEY_MAX_S and not self.restart_req and time.time() - self.last_restart > 2.0:
                        self.restart_req = "key"; self.n_keyfix += 1; self._wk_t = time.time()   # xin mãi không có khung khoá → bật lại như cũ
                    elif wt > 0.5: self._cbv_key()                       # nhắc lại (lệnh trước có thể tới lúc bộ nén đang bật lại)
                elif (kw > 0 and getattr(self, "sent", 0) > 0 and getattr(self.enc, "enc", "") == "scrcpy" and not self.restart_req
                      and time.time() - self._wk_t > kw and time.time() - self.last_restart > max(2.0, kw)):
                    self.restart_req = "key"; self.n_keyfix += 1; self._wk_t = time.time()   # bỏ khung rồi chờ khung khoá quá lâu → bật lại bộ nén
                if not self.is_preview and getattr(self.enc, "enc", "") == "scrcpy": self._fps_watch()
                if getattr(self, "_aud_retry_at", 0.0) and time.time() >= self._aud_retry_at and not self._aud_starting and not self._aud_off_sent:
                    self._aud_retry_at = 0.0; threading.Thread(target=self._audio_start_bg, daemon=True).start()
                if self.restart_req and time.time() - self.last_restart > 1.0:
                    rq = self.restart_req; self.restart_req = None
                    down = rq == "quality" and self.kbps_cur is not None and int(self.kbps_cur) < int(self.kbps or 0)
                    if not (rq == "quality" and self._rate_live(defer=down)): await self.restart_video()     # 06/12g: chỉ đổi bitrate → tại chỗ
                self._dims_check(time.time()); self._rtc_idle_key(time.time())
                if not self.is_preview and self._early_down(time.time()): continue      # nhịp sau bật lại bộ nén ở mức mới
                if self._may_raise(time.time()) and self._rtc_raise_ok(time.time()):
                    self.kbps_cur = self._raise_to(time.time()); self.rate_t = time.time()
                    self._rate_save(-1 if self.kbps_cur >= self.kbps_cap * 0.9 else 0)
                    log(f"  {self.name}: mạng ổn → tăng lên {self.kbps_cur} kbps")
                    if not self._rate_live(): await self.restart_video()                         # 06/12g: chỉ đổi bitrate → tại chỗ
            except Closed:
                return
            except Deny as d:
                self.why = self.why or f"báo app {d.code}"
                self.link.send_nowait(S_ERROR, err_json(d.code, d.msg, **getattr(d, "extra", {}))); return
            except Exception as e:                       # bật lại hình lỗi (scrcpy chưa nối được, adb chập chờn…) → thử lại tại chỗ, KHÔNG đóng phiên
                now = time.time()
                self.fail_n = self.fail_n + 1 if now - self.fail_t < 90 else 1; self.fail_t = now
                log(f"  {self.name}: bật lại hình lỗi (lần {self.fail_n}): {str(e).strip()[:160] or type(e).__name__}")
                recent_vid = (now - float(getattr(self, "last_vid_t", 0.0) or 0.0)) <= 5.0   # 17/12a · #208: có hình trong 5 giây gần nhất → KHÔNG cắt vì kdl
                rs_info = {}
                rs = None if (self.is_preview or recent_vid) else await asyncio.to_thread(restarting, getattr(self, "phone", None), rs_info)
                if rs is not None:                       # 16/11c: máy đang khởi động lại → báo chờ (app tự vào lại khi máy lên)
                    _note_kdl(self.name, "monitor", rs_info.get("why", ""))
                    self.why = f"máy đang khởi động lại ({rs_info.get('why', '?')})"
                    self.link.send_nowait(S_ERROR, err_json("OFFLINE", wake_msg(("kdl", rs)), **wake_extra(("kdl", rs))))
                    return
                if isinstance(e, AdbGone) and self.fail_n >= 2 and not self.is_preview:
                    # adb không thấy máy 2 lần liền (máy vừa tắt / treo giữa chừng) → không thử mù tới 6 lần: gọi bật máy đang TẮT + báo rõ
                    wk = await asyncio.to_thread(boot_if_off, self.phone)
                    self.why = "adb không thấy máy (máy tắt / Android treo)"
                    self.link.send_nowait(S_ERROR, err_json("OFFLINE", wake_msg(wk), **wake_extra(wk)))
                    return
                if self.fail_n >= 6:
                    self.why = "bật lại hình lỗi 6 lần"
                    self.link.send_nowait(S_ERROR, err_json("OFFLINE", MSG_NOVIDEO, fix="reboot"))
                    return
                self.restart_req = self.restart_req or "retry"
                await asyncio.sleep(min(8.0, 1.5 * self.fail_n)); continue
            if time.time() - t_stat >= 2:
                dt = time.time() - t_stat
                efps_now = round((self.n_in - i0) / dt, 1)
                st = {"fps": round((self.sent - s0) / dt, 1), "kbps": int((self.bytes - b0) * 8 / dt / 1000), "drop": self.drop,
                      "enc": self._enc_name(), "q": self.cur_q, "w": self.vw, "h": self.vh, "lag": self.lag_ms}
                # 17/12a · #203: đo tụt khung phía MÁY CHỦ (chỉ xét phiên đang chuyển động / WGC và mạng khách không nghẽn)
                is_wgc = isinstance(getattr(self, "src", None), (WindowSource, NemuSource))
                net_ok = (time.time() - float(getattr(self, "last_cong", 0.0) or 0.0) > 10.0) and (self.lag_ms < 250) and (float((self.rtc_st or {}).get("loss") or 0) < 0.05)
                tgt_fps = max(15, min(int(self.fps or 30), 30))
                self._lag_active = (not self.is_preview) and net_ok and (is_wgc or efps_now >= 3.0)
                self._lag_slow = self._lag_active and (efps_now < tgt_fps * 0.45)
                _ntc = notice_for(self.name) if not self.is_preview else ""
                if _ntc: st["notice"] = _ntc
                kc = getattr(self, "kbps_cur", None)
                if (getattr(self, "q", "") == "auto" and kc and kc < getattr(self, "kbps_cap", 0) * 0.6
                        and time.time() - getattr(self, "last_cong", 0.0) < 900):
                    st["weak"] = 1; st["tgt"] = int(kc)                 # app mới: hiện "mạng yếu — đã giảm nét để mượt"
                if self.rtc_on:                                        # 06/12a+b: hình đang đi đường UDP
                    st["u"] = 1; rs_ = self.rtc_st or {}; cs_ = self.rtc_cst or {}
                    if rs_.get("rtt") is not None: st["urtt"] = rs_.get("rtt")
                    if self.t_au > 0: st["la"] = round(max(0.0, time.time() - self.t_au), 2)   # 06/12g: khung cuối đi UDP cách đây bao lâu — app / web chỉ báo "UDP đứng" khi máy chủ gửi khung SAU khung cuối nó nhận (màn đứng yên ≠ đứng hình)
                    if self._adm(): st["ubwe"] = rs_.get("bwe"); st["uloss"] = round(float(rs_.get("loss") or 0) * 100, 1); st["uin"] = self.rtc_in_n
                    if self._adm():
                        if rs_.get("q") is not None: st["uq"] = rs_.get("q")
                        if rs_.get("qdrop") is not None: st["uqdrop"] = rs_.get("qdrop")
                        if rs_.get("pace_ms") is not None: st["upace_ms"] = rs_.get("pace_ms")
                        _jbt = cs_.get("jb_t") if cs_.get("jb_t") is not None else rs_.get("jb_t")
                        if _jbt is not None: st["ujb_t"] = _jbt
                        if cs_.get("pair"): st["upair"] = str(cs_.get("pair"))[:24]   # 06/12e: "host→relay" = hình đi UDP qua VPS trung chuyển
                if self.gfx: st["gfx"] = 1                             # 28/11b: màn máy đang lỗi hiển thị → web / app nhắc + nút Khởi động lại máy
                if self._adm():                                        # 28/11a: thông số kỹ thuật CHỈ cho admin (khách không thấy cách máy chủ làm)
                    st["ctl"] = self.ctl.mode if self.ctl and self.ctl.ready.is_set() else "…"
                    st["efps"] = round((self.n_in - i0) / dt, 1)       # 27/11e: bộ nén ra bao nhiêu khung/giây (kể cả khung bị bỏ)
                    if getattr(self.enc, "kf_kb", 0): st["kfk"] = self.enc.kf_kb       # 22/12f: cỡ khung khoá gần nhất (KB)
                    if getattr(self.enc, "kf_dip", 0): st["kfd"] = self.enc.kf_dip     # … khi xin bằng lệnh K có hạ mức
                    if float(getattr(self.enc, "_over", 1.0) or 1.0) < 1.0: st["ovr"] = round(self.enc._over, 2)   # 22/12f: hệ số bù bộ nén phát vượt mức
                    st["rs"] = self.n_restart; st["rk"] = self.n_keyfix   # số lần bật lại bộ nén · trong đó vì chờ khung khoá
                    if self.n_seam: st["sm"] = self.n_seam                # 01/01r5 · #162: số lần đổi bộ nén không đứng hình
                    if int(getattr(self.enc, "decl", 0) or 0) > 0: st["dfps"] = self.enc.decl   # 05/12b: số khung/giây đang khai cho bộ nén
                    if _VMODE["v"]: st["vm"] = _VMODE["v"] + ("/adb" if self.from_android and _VMODE["v"] != "scrcpy" else "") + ("·ff44" if _FFNV["legacy"] else "")   # 28/12b: cách lấy hình máy chủ (/adb = máy này lùi về scrcpy)
                    if _NEMU["why"]: st["nemu"] = str(_NEMU["why"])[:80]      # 28/12b: vì sao không dùng bộ vẽ MuMu
                    if isinstance(self.src, NemuSource): st.update(self.src.diag())   # 28/12f: uf = khung ĐỔI / giây · t2f = chạm → khung đổi (ms, trong máy chủ)
                    if getattr(self, "aud", None) is not None or getattr(self, "aud_sent", 0) > a0:
                        st["au"] = round((self.aud_sent - a0) / dt, 1)       # 05/12c · H: gói tiếng/giây (giữ dạng số như 05/12c)
                    if getattr(self, "_sil_info", None):
                        st["sil"] = self._sil_info                            # 05/12d: thời điểm + số luồng loa hạ về Min lần gần nhất của phiên
                    if self.dr: st["dr"] = dict(self.dr)              # bỏ khung vì đâu (lag / q / wk / full / cut)
                    if self.a9: st["a9"] = 1
                    if self.n_kreq: st["kq"] = self.n_kreq            # 27/11f: số lần xin khung khoá cbvideo
                    cs = getattr(self.enc, "cstat", None) if self._cbv() else None
                    if cs: st["cbs"] = cs                              # 27/11g: cbvideo — khung vào / nạp / ra mỗi giây + ms đọc hình / đổi màu
                self.link.send_nowait(S_STATS, json.dumps(st).encode())
                t_stat = time.time(); s0, b0, i0, a0 = self.sent, self.bytes, self.n_in, getattr(self, "aud_sent", 0)

    def _on_clip(self, text):                                  # luồng điều khiển → vòng chính
        if not self.closed:
            try: self.loop.call_soon_threadsafe(self.link.send_nowait, S_CLIP, text.encode("utf-8"))
            except RuntimeError: pass

    async def kick(self):
        self.why = self.why or "mở ở nơi khác"
        self.link.send_nowait(S_ERROR, json.dumps({"code": "KICKED", "msg": "Máy đang được mở ở nơi khác."}, ensure_ascii=False).encode())
        await self.finish()

    async def finish(self):
        if self.closed: return
        self.closed = True
        if SESSIONS.get(self.pid) is self: SESSIONS.pop(self.pid, None)
        if getattr(self, "ctl_tok", ""): CTL_SESS.pop(self.ctl_tok, None); self.ctl_tok = ""
        if self.rtc_sid: RTC_HUB.close(self.rtc_sid); self.rtc_sid = 0      # 06/12a
        mark_seen(self.phone, write=True)                    # lúc rời máy = mốc tính "rảnh" của máy
        objs = [x for x in (self.enc, self.src, self.ctl, getattr(self, "aud", None)) if x]
        def stop_all():
            for x in objs:
                try: x.stop()
                except Exception: pass
        threading.Thread(target=stop_all, daemon=True).start()    # tắt ffmpeg / quay / scrcpy ở luồng riêng (không chặn máy chủ)
        await self.link.close()
        try: self._rate_save()
        except Exception: pass
        if self.n_keyfix: log(f"  {self.name}: bật lại bộ nén {self.n_keyfix} lần để lấy khung khoá (chờ quá lâu sau khi bỏ khung)")
        if getattr(self, "os", "?") and self.os != "?" and f"os={self.os}" not in (self.why or ""):
            self.why = f"{self.why} · os={self.os}" if self.why else f"os={self.os}"
        log(f"■ {self.name} đóng (gửi {self.sent} khung, bỏ {self.drop}" + (f", {self.kbps_cur} kbps" if self.kbps_cur else "") + ")"
            + f" · {int(time.time() - getattr(self, 't_start', time.time()))} giây" + (f" · {self.why}" if getattr(self, "why", "") else ""))


# ================================================================ XEM TRƯỚC TRỰC TIẾP (ô máy trong danh sách / "Xem tất cả" của app)
PREVIEW_MAX = int(C.get("PREVIEW_MAX") or 40)            # tối đa số ô xem trước cùng lúc trên máy chủ này
PREVIEW_PER_PHONE = 3                                    # mỗi máy tối đa 3 ô (chủ máy + người được chia sẻ trên vài thiết bị)
PREVIEW_FPS = 8
PREVIEWS = {}                                            # mã máy → [Preview…]


class Preview(Session):
    """Hình NHỎ (cạnh dài ≤ 480), 8 khung/giây, ít dữ liệu; KHÔNG điều khiển; KHÔNG đá phiên điều khiển đang mở và không bị
       phiên điều khiển đá (nhiều thiết bị xem cùng lúc). Hình lấy THẲNG từ Android (scrcpy-server nén ngay trong máy): không đụng
       tới cửa sổ giả lập (phiên điều khiển đang quay cửa sổ không bị xê dịch / mất hình) và không tốn ffmpeg của máy chủ."""
    is_preview = True

    def __init__(self, link, me, phone, hello, t_hello):
        super().__init__(link, me, phone, hello, t_hello)
        try: self.pmax = max(160, min(480, int(hello.get("maxh") or 480)))
        except (TypeError, ValueError): self.pmax = 480
        self.q = self.cur_q = "eco"

    def _dims(self):
        try: fps = max(2, min(PREVIEW_FPS, int(self.phone.get("fps") or 30)))
        except (TypeError, ValueError): fps = PREVIEW_FPS
        sw, sh = self.src.cw, self.src.ch
        sc = min(1.0, self.pmax / max(sw, sh, 1))
        ow, oh = (sw, sh) if sc >= 0.999 else (max(16, int(sw * sc) & ~7), max(16, int(sh * sc) & ~7))
        kbps = max(120, int(320 * (max(ow, oh) / 480) ** 2))
        self.kbps_cap = self.kbps_cur = kbps
        return ow, oh, fps, kbps

    def _start_video(self, cpu=False):
        if video_mode() == "fake": return super()._start_video(cpu=True)     # chạy thử (không có Android) → hình giả
        return self._start_video_scrcpy()

    def _congested(self, hard=False):                    # mạng chậm → chỉ bỏ khung (không bật lại bộ nén cho ô nhỏ)
        self.calm_since = time.time()

    async def _receiver(self):
        while not self.closed:
            try:
                t, p = await asyncio.wait_for(self.link.recv(), 15)
            except asyncio.TimeoutError:
                if time.time() - self.last_rx <= 15:        # 17/12a · #205: kênh ctl vẫn nhận PING/chạm → phiên còn sống, không cắt oan
                    continue
                raise
            self.last_rx = time.time()
            try:
                if t == C_ACK and len(p) >= 8: self._on_ack(struct.unpack(">Q", p[:8])[0])
                elif t == C_PING: self.link.send_nowait(S_PONG, p[:8])
                elif t == C_KEYFRAME:
                    self._ask_key()                         # 22/12d
                elif t == C_BYE: return
            except (ValueError, TypeError, struct.error):
                pass

    async def run(self):
        if sum(len(v) for v in PREVIEWS.values()) >= PREVIEW_MAX:
            self.link.send_nowait(S_ERROR, json.dumps({"code": "BUSY", "msg": "Máy chủ đang bận — tạm tắt hình xem trước."}, ensure_ascii=False).encode())
            await self.link.close(); return
        lst = PREVIEWS.setdefault(self.pid, [])
        while len(lst) >= PREVIEW_PER_PHONE:                                # ô cũ nhất nhường chỗ — báo để app đó thôi nối lại (không giành qua lại)
            old = lst[0]
            try: old.link.send_nowait(S_ERROR, json.dumps({"code": "PREVIEW_LIMIT", "msg": "Máy đang được xem trước ở nhiều nơi."}, ensure_ascii=False).encode())
            except Exception: pass
            await old.finish()
            if old in lst: lst.remove(old)
        lst = PREVIEWS.setdefault(self.pid, []); lst.append(self)
        mark_seen(self.phone, write=True)
        log(f"▷ xem trước {self.name} ← {self.me['uid'][:8]} ({self.link.kind})")
        try:
            async with self.vlock:
                w, h = await asyncio.to_thread(self._start_video)
            self.last_restart = time.time()
        except Closed:
            await self.finish(); return
        except Deny as d:
            self.link.send_nowait(S_ERROR, err_json(d.code, d.msg, **getattr(d, "extra", {}))); await self.finish(); return
        except AdbGone:                                        # máy tắt / Android chưa lên: ô đứng yên, thử lại sau (xem trước KHÔNG bật máy)
            self.link.send_nowait(S_ERROR, err_json("OFFLINE", "Máy đang tắt hoặc đang khởi động lại.")); await self.finish(); return
        except Exception as e:
            log("  lỗi bật hình xem trước:", repr(e))
            self.link.send_nowait(S_ERROR, json.dumps({"code": "INTERNAL", "msg": "Chưa bật được hình xem trước."}, ensure_ascii=False).encode())
            await self.finish(); return
        if self.closed: return
        self.wait_key = True
        self.link.welcomed = True
        self.link.send_nowait(S_WELCOME, json.dumps({"ok": True, "w": w, "h": h, "fps": self.fps, "kbps": self.kbps, "codec": "h264",
                                                      "enc": self._enc_name(), "name": self.phone.get("name") or self.name,
                                                      "android": str(self.phone.get("android") or ""), "q": "preview", "preview": True},
                                                     ensure_ascii=False).encode())
        tasks = [asyncio.create_task(x) for x in (self._sender(), self._receiver(), self._monitor())]
        done, pend = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for t in pend: t.cancel()
        await self.finish()

    async def finish(self):
        if self.closed: return
        self.closed = True
        lst = PREVIEWS.get(self.pid) or []
        if self in lst: lst.remove(self)
        if not lst: PREVIEWS.pop(self.pid, None)
        mark_seen(self.phone, write=True)
        objs = [x for x in (self.enc, self.src) if x]
        def stop_all():
            for x in objs:
                try: x.stop()
                except Exception: pass
        threading.Thread(target=stop_all, daemon=True).start()
        await self.link.close()
        log(f"▫ xem trước {self.name} đóng ({self.sent} khung)")


# ================================================================ MÁY NGỦ: ghi ai đang xem · khách mở máy đang ngủ → bật lại
# phonectl idle (cloudphoned gọi ~2 phút/lần) cho máy rảnh lâu NGỦ và đọc redroid/viewers.json (ghi mỗi 30 giây) để KHÔNG BAO GIỜ
# tắt máy đang có người xem. Khách mở máy đang ngủ → gọi `phonectl wake TÊN`: web / app Android nhận OFFLINE "đang thức dậy" (tự thử
# lại vài giây / lần, tự vào khi máy lên) · app PC (gặp lỗi là dừng) được GIỮ kết nối tới khi máy lên rồi vào luôn · ô xem trước của
# máy đang ngủ đứng yên (mở danh sách máy KHÔNG đánh thức cả loạt máy).
VIEW_F = os.path.join(B, "redroid", "viewers.json")
PHONECTL = os.path.join(B, "phonectl.py")
WAKE_HOLD_S = 240              # app PC chờ máy thức dậy tối đa 4 phút
WAKE_RETRY_S = 60              # bật lại lỗi → 1 phút sau khách mở mới thử bật lần nữa
WAKE_SLOW_S = 150              # 17/11g: thức dậy / bật lại quá ngần này giây → câu báo "lâu hơn bình thường"
_SEEN = {}                     # "cổng adb" → lúc có người xem gần nhất
_WAKING = {}                   # tên máy → lần bật lại gần nhất {proc, t, ready, done, ok, msg, end}


def mark_seen(phone, write=False):
    port = str((phone or {}).get("port") or "")
    if port and port != "0": _SEEN[port] = time.time()
    if write and not SELFTEST: write_seen()


def write_seen():
    t = time.time()
    for s in list(SESSIONS.values()) + [x for lst in list(PREVIEWS.values()) for x in lst]:
        if not s.closed: mark_seen(s.phone)
    for k in [k for k, v in _SEEN.items() if t - v > 3 * 86400]: _SEEN.pop(k, None)
    try:
        os.makedirs(os.path.dirname(VIEW_F), exist_ok=True)
        with open(VIEW_F + ".tmp", "w", encoding="utf-8") as f: json.dump({"t": t, "wake": 1, "ver": BS_VER, "seen": _SEEN}, f)
        os.replace(VIEW_F + ".tmp", VIEW_F)
    except OSError:
        pass                   # phonectl đang đọc đúng lúc (Windows không cho thay file đang mở) → lượt sau ghi lại


async def seen_loop():
    try:
        with open(VIEW_F, encoding="utf-8") as f: _SEEN.update({str(k): float(v) for k, v in (json.load(f).get("seen") or {}).items()})
    except Exception:
        pass                   # chưa có file / hỏng → bắt đầu trống
    while True:
        write_seen()
        try: _slice_mem_save()                         # 17/11f: nhớ cách chia lát của từng máy qua lần bật lại phát hình
        except Exception: pass
        await asyncio.sleep(30)


def _pid_alive(pid):
    if WIN:                    # KHÔNG dùng os.kill(pid, 0) trên Windows (= tắt tiến trình)
        try:
            h = _K32.OpenProcess(0x1000, False, int(pid))
            if not h: return False
            try:
                c = ctypes.c_ulong(); ok = ctypes.windll.kernel32.GetExitCodeProcess(ctypes.c_void_p(h), ctypes.byref(c))
                return not ok or c.value == 259                  # STILL_ACTIVE
            finally: _K32.CloseHandle(h)
        except Exception:
            return True
    try: os.kill(int(pid), 0); return True
    except (OSError, ValueError): return False


def _proc_ct(pid):
    """16/11e: giờ (giây, Unix) chương trình số pid được chạy — khác giờ ghi trong dấu = số PID đã bị Windows dùng lại cho chương trình khác."""
    try:
        pid = int(pid)
        if WIN:
            h = _K32.OpenProcess(0x1000, False, pid)
            if not h: return None
            try:
                c, e_, kt, ut = (ctypes.c_ulonglong() for _ in range(4))
                if not ctypes.windll.kernel32.GetProcessTimes(ctypes.c_void_p(h), ctypes.byref(c), ctypes.byref(e_), ctypes.byref(kt), ctypes.byref(ut)):
                    return None
                return c.value / 1e7 - 11644473600.0
            finally: _K32.CloseHandle(h)
        st = open(f"/proc/{pid}/stat").read().rsplit(")", 1)[1].split()
        bt = next(float(l.split()[1]) for l in open("/proc/stat") if l.startswith("btime"))
        return bt + int(st[19]) / os.sysconf("SC_CLK_TCK")
    except Exception:
        return None


def _alive_who(pid, ct=None):
    """Chương trình số pid (chạy lúc ct, nếu dấu có ghi) CÒN đang chạy? Cùng số mà khác giờ chạy → chương trình khác → False."""
    pid = str(pid or "").strip()
    if not pid.isdigit() or not _pid_alive(pid): return False
    try:
        if ct not in (None, ""):
            now_ct = _proc_ct(pid)
            if now_ct is not None and abs(now_ct - float(ct)) > 3: return False
    except (TypeError, ValueError):
        pass
    return True


_PRIO_T = {}
def _prio_touch(name):
    """17/11f: khách đang CHỜ đúng máy mà lệnh khác (đợt bật hàng loạt sau khi máy chủ khởi động lại) đang giữ máy đó trong hàng chờ
       → ghi redroid/prio_<tên>.flag: phonectl thấy dấu thì cho máy đó lên TRƯỚC (không chờ hết hàng). Mỗi máy tối đa 20 giây / lần."""
    if not name or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", str(name)): return
    now = time.time()
    if now - _PRIO_T.get(name, 0) < 20: return
    _PRIO_T[name] = now
    try:
        with open(os.path.join(B, "redroid", f"prio_{name}.flag"), "w") as f: f.write(str(int(now)))
    except OSError: pass


def boot_wave():
    """Đợt bật hàng loạt (phonectl bootall, 17/11f) đang chạy? → {"total", "left": [tên máy chưa lên]} · không → None."""
    try:
        with open(os.path.join(B, "redroid", "bootall.json"), encoding="utf-8") as fh: d = json.load(fh)
        if time.time() - float(d.get("t") or 0) > 45 or not _pid_alive(d.get("pid") or 0): return None
        return d if isinstance(d.get("left"), list) else None
    except (OSError, ValueError, TypeError, AttributeError):
        return None


def _wake_lock_alive(name):
    """`phonectl wake` (vd do bluestream TRƯỚC khi khởi động lại gọi) còn đang bật máy này?"""
    f = os.path.join(B, "redroid", f"wake_{name}.lock")
    try:
        if time.time() - os.path.getmtime(f) > 900: return False
        with open(f) as fh: pid = fh.read().strip()
        return pid.isdigit() and _pid_alive(pid)
    except OSError:
        return False


KDL_SLOW_S = 180                   # 16/11e: đang khởi động lại quá chừng này giây → câu báo "máy chủ đang bận nên lâu hơn bình thường"
RESTART_WIN_S = 300                # phonectl ghi redroid/restart_<tên>.json lúc khởi động lại → trong 5 phút: Android chưa xong = "đang khởi động lại"
RESTART_RECHECK_S = 3.0            # 17/12a · #208: chỉ coi "đang khởi động lại" khi boot_done sai 2 lần liên tiếp cách ≥ 3 giây
_RS_OK = {}                        # tên máy → lúc đã thấy Android lên xong sau lần khởi động lại gần nhất


def _note_kdl(name, caller, why=""):
    """17/12a · #208: mỗi lần gửi kdl ghi vt_note + nhật ký đầy đủ lý do (file dấu nào, ai gọi) để đếm được."""
    vt_note("kdl")
    log(f"🔄 kdl {name or '?'} [{caller}] · dấu={why or '?'}")


def boot_state(serial):
    """17/12a · #208: phân biệt 3 trạng thái: 'ok' (boot_completed=1) · 'no' (trả lời rõ chưa xong) · 'unk' (adb hết giờ / lỗi nối)."""
    if SELFTEST: return "ok"
    adb_connect(serial)
    code, out, _ = adb(serial, "shell", "getprop", "sys.boot_completed", timeout=6)
    if code == -2: return "ok"                             # không có chương trình adb → không kết luận
    if code != 0: return "unk"                             # adb hết giờ / chập chờn = "không rõ", KHÔNG phải "chưa lên"
    return "ok" if (out or "").strip() == "1" else "no"


def boot_done(serial):
    """Android đã khởi động XONG (sys.boot_completed = 1)? Giữ tương thích ngược; adb hết giờ → None ('không rõ')."""
    st = boot_state(serial)
    if st == "ok": return True
    if st == "no": return False
    return None


def _op_mark_t(iv):
    """phonectl (16/11b) đang làm dở với máy số iv (vừa TẮT máy để khởi động lại / đổi cấu hình / root…) → lúc ghi dấu; không → None."""
    f = os.path.join(B, "redroid", f"op_{iv}.mark")
    try:
        t = os.path.getmtime(f)
        if time.time() - t > RESTART_WIN_S: return None
        with open(f) as fh: w = fh.read().split()                # "PID GIỜ_CHẠY" (phonectl 16/11e) · "PID" (bản cũ)
        return t if w and _alive_who(w[0], w[1] if len(w) > 1 else None) else None
    except (OSError, ValueError):
        return None


def restarting(phone, detail=None):
    """16/11c + 17/12a · #208: máy đang được KHỞI ĐỘNG LẠI → số giây đã chờ; không → None.
       adb hết giờ = 'không rõ' (không coi là chưa lên). Chỉ coi đang khởi động lại khi:
       (a) tiến trình phonectl restart đang chạy, HOẶC
       (b) có dấu restart_<tên>.json hoặc op_<iv>.mark thật < 300 giây VÀ boot_done() trả False (sai rõ ràng, không phải hết giờ)
           2 lần liên tiếp cách nhau ≥ 3 giây."""
    phone = phone if isinstance(phone, dict) else {}
    name = phone.get("container") or ""
    if not name or SELFTEST: return None
    ps = phones_json().get(name) or {}
    now = time.time(); t0 = None; alive = False; mark_why = ""
    rs_f = f"restart_{name}.json"
    try:
        with open(os.path.join(B, "redroid", rs_f), encoding="utf-8") as fh: d = json.load(fh)
        t = float(d.get("t") or 0)
        if 0 <= now - t < RESTART_WIN_S:
            t0 = t; pid = str(d.get("pid") or "")
            alive = _alive_who(pid, d.get("ct"))
            mark_why = rs_f
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    if alive:
        if isinstance(detail, dict): detail["why"] = f"{rs_f}:pid"
        return max(0, int(now - t0))                       # phonectl restart còn đang tắt / bật máy
    port = ps.get("port") or phone.get("port")
    iv = str(ps.get("idx", "")).strip()
    m = _op_mark_t(iv) if iv.isdigit() else None           # lệnh khác (đổi cấu hình, root…) vừa tắt máy và còn làm dở (< 300s)
    if m is not None and not mark_why: mark_why = f"op_{iv}.mark"
    if m is None and (t0 is None or _RS_OK.get(name, 0) >= t0): return None
    if not port: return None
    ser = f"127.0.0.1:{port}"
    b1 = boot_done(ser)
    if b1 is True:
        if t0 is not None: _RS_OK[name] = now              # Android đã lên sau lần khởi động lại này
        return None
    if b1 is None:
        return None                                        # adb hết giờ = "không rõ" → KHÔNG báo oan kdl
    # b1 is False (Android trả lời rõ chưa boot xong) → chờ ≥ 3 giây kiểm lại lần 2
    if RESTART_RECHECK_S > 0:
        time.sleep(RESTART_RECHECK_S)
    b2 = boot_done(ser)
    if b2 is False:
        if isinstance(detail, dict): detail["why"] = f"{mark_why or 'mark'}+boot2x"
        return max(0, int(time.time() - min(x for x in (t0, m) if x is not None)))
    if b2 is True and t0 is not None:
        _RS_OK[name] = time.time()
    return None


def _wake_reader(name, w):
    p = w["proc"]; last = ""
    try:
        for ln in p.stdout:
            ln = ln.strip()
            if not ln: continue
            last = ln
            if ln.startswith("WAKE_RUNNING"): w["running"] = True      # phonectl 16/11: máy ĐANG CHẠY sẵn (không bật gì) → chỉ chờ Android trả lời
            if ln.startswith("WAKE_READY"):
                w["ready"] = True; log(f"☀ {name}: Android đã lên sau {int(time.time() - w['t'])} giây → khách vào được")
    except Exception:
        pass
    rc = p.wait()
    w["ok"] = rc == 0 and (w["ready"] or last.startswith("WAKE_OK"))
    w["msg"], w["end"], w["done"] = last[:200], time.time(), True
    how = "xong" if w["ok"] else "chờ lệnh khác" if last.startswith("WAKE_BUSY") else "LỖI"     # WAKE_BUSY: lệnh khác đang làm dở với máy đó → vài giây sau thử lại
    log(f"☀ {name}: {how} — {last[:160] or f'mã {rc}'} ({int(w['end'] - w['t'])} giây)")
    if how == "LỖI" and not last.startswith("WAKE_NO"): _diag_async(name)


_DIAG_T = {}                   # tên máy → lần khám gần nhất
def _diag_async(name):
    """17/11g: bật máy LỖI → gọi `phonectl khammay TÊN` (CHỈ ĐỌC, không sửa / không tắt bật gì) ở luồng nền, ghi dòng kết luận vào nhật ký
       (lệnh A đọc lại để báo admin VÌ SAO máy không lên). Mỗi máy tối đa 1 lần / 10 phút. Không bao giờ ném lỗi."""
    try:
        now = time.time()
        if now - _DIAG_T.get(name, 0) < 600: return
        _DIAG_T[name] = now
        def run():
            try:
                r = subprocess.run([sys.executable, PHONECTL, "khammay", name], cwd=B, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                   encoding="utf-8", errors="replace", timeout=180, creationflags=NOWIN)
                for ln in (r.stdout or "").splitlines():
                    ln = ln.strip()
                    if ln.startswith("KHAMMAY " + name + ":") or ln.startswith("dấu hiệu sập:"): log("🩺 " + ln[:300])
            except Exception as e:
                log(f"🩺 {name}: không khám được ({e!r})"[:200])
        threading.Thread(target=run, daemon=True).start()
    except Exception:
        pass


def _start_wake(name, why=""):
    """why="off": adb không thấy máy lúc khách mở (không phải máy ngủ) — thông báo cho khách khác đi."""
    t = time.time()
    try:
        p = subprocess.Popen([sys.executable, PHONECTL, "wake", name], cwd=B, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, creationflags=NOWIN, text=True, encoding="utf-8", errors="replace")
    except OSError as e:
        _WAKING[name] = {"proc": None, "t": t, "ready": False, "done": True, "ok": False, "msg": f"không chạy được phonectl: {e}", "end": t,
                         "why": why, "running": False}
        log(f"☀ {name}: không gọi được phonectl wake: {e!r}"); return
    w = _WAKING[name] = {"proc": p, "t": t, "ready": False, "done": False, "ok": False, "msg": "", "end": 0.0, "why": why, "running": False}
    log(f"☀ {name}: khách mở máy đang NGỦ → bật lại" if why != "off" else
        f"☀ {name}: khách mở máy mà adb không thấy máy (máy tắt / Android chưa lên) → gọi phonectl wake (chỉ bật máy đang TẮT, không khởi động lại máy đang chạy)")
    threading.Thread(target=_wake_reader, args=(name, w), daemon=True).start()


def _wk_live(w):
    """Lệnh bật máy đang chạy → tình trạng báo khách: máy ngủ "day" · máy tắt "bat" · máy đang chạy mà Android chưa trả lời quá lâu "treo"."""
    el = time.time() - w["t"]; s = int(el)
    if w.get("why") != "off": return ("day", s)
    return ("treo", s) if w.get("running") and el > HUNG_S else ("bat", s)


def boot_if_off(phone):
    """adb KHÔNG thấy máy lúc khách mở / đang xem (máy tắt mà không phải "ngủ", Android treo, máy không có trên máy chủ này…).
       Gọi `phonectl wake TÊN`: phonectl CHỈ bật máy đang TẮT (máy đang chạy thì chỉ chờ Android — không bao giờ khởi động lại máy
       đang chạy của khách), máy admin tạm dừng thì không bật. Trả (tình trạng, giây đã chờ | lý do):
       "bat" đang bật · "treo" máy chạy mà Android không trả lời · "loi" bật lỗi · "khoa" máy đang tạm dừng · "mat" máy chủ không có máy này."""
    name = phone.get("container") or ""
    if SELFTEST or not name: return ("loi", "")
    now = time.time(); w = _WAKING.get(name)
    if w and not w["done"]:
        return ("treo", int(now - w["t"])) if w["ready"] else _wk_live(w)     # phonectl báo máy lên rồi mà adb ở đây vẫn không thấy → gợi ý khởi động lại
    if _wake_lock_alive(name): _prio_touch(name); return ("bat", 0)          # 17/11f: lệnh khác đang bật (đợt bật hàng loạt) → cho máy này lên trước
    if w:
        age = now - w["end"]
        if not w["ok"] and age < WAKE_RETRY_S and not w["msg"].startswith("WAKE_BUSY"):
            if w["msg"].startswith("WAKE_NO"): return ("khoa", w["msg"])
            return ("treo" if w.get("running") else "loi", w["msg"])
        if w["ok"] and age < BOOT_AGAIN_S: return ("treo", 0)
    pj = phones_json()
    if pj and name not in pj: return ("mat", "")
    if not BOOT_IF_OFF: return ("loi", "BOOT_IF_OFF=0")
    _start_wake(name, why="off")
    return ("bat", 0)


def wake_check(phone, start=True):
    """None = máy thức → mở bình thường. Không thì ("ngu" | "day" | "loi" | "kdl", giây đã chờ | lý do).
       start=True (phiên điều khiển): máy đang ngủ → tự gọi bật lại. Xem trước (start=False) không đánh thức máy."""
    name = phone.get("container") or ""
    if not name: return None
    rs_info = {}
    rs = restarting(phone, rs_info)                             # 16/11c: đang khởi động lại → chờ, khỏi cố lấy hình rồi báo lỗi
    if rs is not None:
        _note_kdl(name, "wake_check", rs_info.get("why", ""))
        return ("kdl", rs)
    w = _WAKING.get(name)
    if w and not w["done"]:
        return None if w["ready"] else _wk_live(w)
    ps = phones_json().get(name) or {}
    if not (ps.get("sleep") and ps.get("hold")):        # dấu ngủ + hold = đang ngủ thật (dấu sót mà hold đã gỡ → máy thức)
        if not _wake_lock_alive(name): return None
        if start: _prio_touch(name)                     # 17/11f: khách đang chờ máy này → lên trước trong đợt bật
        return ("day", 0)
    if not start: return ("ngu", 0)
    if _wake_lock_alive(name): return ("day", 0)
    if w and not w["ok"] and time.time() - w["end"] < WAKE_RETRY_S and not w["msg"].startswith("WAKE_BUSY"):
        return ("loi", w["msg"])                       # vừa bật lỗi → chưa thử lại ngay (WAKE_BUSY = lệnh khác đang bật máy này: chờ tiếp)
    _start_wake(name)
    return ("day", 0)


def wake_msg(wk):
    k = wk[0]; s = wk[1] if isinstance(wk[1], int) else 0
    t = f", đã {s} giây" if s >= 5 else ""
    if k == "loi": return "Máy chưa bật lại được — máy chủ sẽ tự thử lại. Bấm “Khởi động lại máy” để sửa nhanh; quá 5 phút vẫn vậy thì báo hỗ trợ."
    if k in ("bat", "day") and boot_wave():             # 17/11f: máy chủ vừa khởi động lại, đang bật lại hàng loạt
        return "🔄 Máy chủ vừa khởi động lại và đang bật lại các máy — máy của bạn được ưu tiên vì bạn đang mở" + t + ". Khoảng 1–3 phút, tự vào khi máy lên; dữ liệu giữ nguyên."
    if k in ("bat", "day") and s >= WAKE_SLOW_S:        # 17/11g: quá 2,5 phút → nói thật (máy chủ bận / đang tự sửa máy), dặn cứ chờ
        return ("⏳ Máy lên lâu hơn bình thường" + t + " — máy chủ đang bận hoặc đang tự sửa máy sau sự cố. Cứ để yên: máy tự vào khi lên "
                "(tối đa khoảng 5 phút), dữ liệu giữ nguyên.")
    if k == "bat": return "🔄 Máy đang được bật lại — khoảng 1–2 phút" + t + ". Tự vào khi máy lên."
    if k == "kdl" and s >= KDL_SLOW_S:                 # 16/11e: quá 3 phút → nói thật là máy chủ đang bận (trước cứ "khoảng 1–2 phút, đã 348 giây")
        return "🔄 Máy đang khởi động lại — máy chủ đang bận nên lâu hơn bình thường" + t + ". Bạn có thể thoát ra, máy vẫn tự khởi động; mở lại là vào."
    if k == "kdl": return "🔄 Máy đang khởi động lại — khoảng 1–2 phút" + t + ". Bạn có thể thoát ra, máy vẫn tự khởi động; mở lại là vào."
    if k == "treo": return "Máy đang bật nhưng Android chưa trả lời" + t + ". Chờ thêm ít phút, hoặc bấm “Khởi động lại máy” để sửa nhanh (1–2 phút, dữ liệu giữ nguyên)."
    if k == "khoa": return "Máy đang tạm dừng trên máy chủ. Bấm “Khởi động lại máy” để bật lại; không được thì báo hỗ trợ."
    if k == "mat": return "Máy chủ chưa có máy này (có thể đang được tạo lại). Chờ ít phút; vẫn vậy thì báo hỗ trợ kèm tên máy."
    return "💤 Máy đang thức dậy sau khi tự nghỉ (lâu không dùng) — thường 1–2 phút" + t + ". Tự vào khi máy lên."


def wake_extra(wk):
    """Trường phụ của S_ERROR cho app mới: boot=1 máy đang được bật (cứ chờ) · fix="reboot" nên hiện nút Khởi động lại máy."""
    k = wk[0]
    return {"boot": 1 if k in ("day", "bat", "treo", "kdl") else 0, "fix": "reboot" if k in ("loi", "treo", "khoa") else ""}


async def hold_for_wake(link, phone, wk):
    """App PC gặp lỗi là dừng hẳn → GIỮ kết nối (trả lời ping: app không tưởng mất mạng) tới khi máy thức dậy rồi vào luôn."""
    t0 = time.time()
    while wk:
        bad = wk[0] in ("loi", "khoa", "treo", "mat")           # không phải cứ chờ là lên → báo luôn (app PC hiện nút Khởi động lại máy)
        if bad or time.time() - t0 > WAKE_HOLD_S:
            if bad: msg, ex = wake_msg(wk), wake_extra(wk)
            elif wk[0] == "kdl": msg, ex = wake_msg(wk), wake_extra(wk)   # 16/11e: đang khởi động lại → báo chờ (app tự thử lại), KHÔNG bảo bấm khởi động lại lần nữa
            elif wk[0] == "day": msg, ex = "Máy chưa thức dậy sau 4 phút — mở lại sau ít phút hoặc báo hỗ trợ.", {"fix": "reboot"}
            else: msg, ex = "Máy chưa lên sau 4 phút — bấm “Khởi động lại máy” hoặc báo hỗ trợ.", {"fix": "reboot"}
            link.send_nowait(S_ERROR, err_json("OFFLINE", msg, **ex)); await link.close(); return False
        mark_seen(phone)
        try:
            t, p = await asyncio.wait_for(link.recv(), 2.5)
            if t == C_PING: link.send_nowait(S_PONG, p[:8])
            elif t == C_BYE: await link.close(); return False
        except asyncio.TimeoutError:
            pass
        wk = await asyncio.to_thread(wake_check, phone, True)
    ps = phones_json().get(phone.get("container") or "") or {}
    if ps.get("port"): phone["port"] = ps["port"]          # cổng adb thật sau khi bật lại
    log(f"☀ {phone.get('container')}: app PC chờ {int(time.time() - t0)} giây → vào máy")
    return True


async def hello_keepalive(link):
    """Từ lúc nhận HELLO tới lúc gửi WELCOME (kiểm quyền qua Supabase, đánh thức máy, quay cửa sổ giả lập chờ 6–15 giây rồi mới
       sang scrcpy…) có thể quá 6 giây = ngưỡng app (web / Android / PC) coi là đứt → app nối lại → phiên mới bắt đầu lại từ đầu
       → khách quay mãi "Đang kết nối lại" không vào được. 2 giây gửi 1 PONG RỖNG: app nào cũng tính là 'có nhận', bỏ qua vì ngắn
       hơn 8 byte (web / Android / PC đều kiểm độ dài từ bản đầu) → app chờ tới khi có hình."""
    n = 0
    try:
        while True:
            await asyncio.sleep(2)
            if link.closed or link.welcomed: break
            link.send_nowait(S_PONG, b""); n += 1
    except asyncio.CancelledError:
        pass
    return n


async def serve_ctl_link(link, hello):
    """14/12a · #144: kênh điều khiển tách riêng (Dual-Channel mode='ctl') — CHỈ chở Touch/Key/Ping/Pong,
       tách hoàn toàn khỏi ống TCP video để trên mạng 4G/5G dù video đang nghẽn thì ping & cảm ứng vẫn 25–45 ms."""
    tok = str(hello.get("ctl") or "").strip()
    sess = CTL_SESS.get(tok) if tok else None
    if sess is None or sess.closed:
        link.send_nowait(S_ERROR, err_json("NO_SESSION", "Phiên điều khiển đã đóng."))
        await link.close(); return
    link.send_nowait(S_WELCOME, json.dumps({"ok": True, "mode": "ctl"}).encode())
    try:
        while not sess.closed and not link.closed:
            t, p = await asyncio.wait_for(link.recv(), 25)
            sess.last_rx = time.time()                     # 17/12a · #205: mọi gói trên kênh ctl giữ phiên chính sống (hết cắt oan sau 15 giây trên iPhone)
            if t == C_PING:
                link.send_nowait(S_PONG, p)
            elif t == C_BYE:
                break
            elif t in RTC_INPUT:
                sess._rtc_input(bytes([t]) + p)
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, EOFError, ssl.SSLError, ValueError, OSError):
        pass
    finally:
        await link.close()


async def serve_link(link):
    ka = None
    try:
        t, p = await asyncio.wait_for(link.recv(), 10)
        t_hello = time.monotonic()
        if PCRELAY and t == PCRELAY.P_HELLO: return await PCRELAY.serve_source(sys.modules[__name__], link, p)     # 21/11a: máy PC cho thuê xin vào trạm
        if t != C_HELLO: raise ValueError("no hello")
        hello = json.loads(p.decode("utf-8"))
        if isinstance(hello, dict) and str(hello.get("mode") or "") == "ctl":
            return await serve_ctl_link(link, hello)                                                               # 14/12a · #144: kênh điều khiển phụ tách riêng
        if PCRELAY and isinstance(hello, dict) and hello.get("pc"): return await PCRELAY.serve_viewer(sys.modules[__name__], link, hello)   # 21/11a: khách mở điều khiển máy PC
        ka = asyncio.ensure_future(hello_keepalive(link))
        try:
            me, phone = await asyncio.to_thread(authorize, hello)
        except Deny as d:
            link.send_nowait(S_ERROR, err_json(d.code, d.msg, **getattr(d, "extra", {}))); await link.close(); return
        preview = str(hello.get("mode") or "") == "preview"
        wk = None if SELFTEST else await asyncio.to_thread(wake_check, phone, not preview)
        if wk:
            if preview:                                    # máy ngủ: ô đứng yên (app thôi nối lại) · đang thức dậy: app thử lại sau
                code, msg = ("PREVIEW_LIMIT", "Máy đang nghỉ — mở máy để bật lại.") if wk[0] == "ngu" else ("OFFLINE", wake_msg(wk))
                link.send_nowait(S_ERROR, err_json(code, msg)); await link.close(); return
            if str(hello.get("client") or "") == "pc":
                if not await hold_for_wake(link, phone, wk): return
            else:
                mark_seen(phone)
                link.send_nowait(S_ERROR, err_json("OFFLINE", wake_msg(wk), **wake_extra(wk))); await link.close(); return
        if preview: await Preview(link, me, phone, hello, t_hello).run()
        else: await Session(link, me, phone, hello, t_hello).run()
    except (asyncio.IncompleteReadError, asyncio.TimeoutError, ConnectionError, EOFError, ssl.SSLError, ValueError, OSError):
        await link.close()
    except Exception as e:
        log("lỗi phiên:", repr(e)); await link.close()
    finally:
        if ka: ka.cancel()


CPAPI_LOCAL = ("127.0.0.1", int(C.get("CPAPI_PORT") or 8010))
HTTP_VERBS = (b"GET ", b"POST", b"PUT ", b"HEAD", b"OPTI", b"DELE", b"PATC")


async def http_to_cpapi(head, reader, writer, line=None):
    """CÔNG CỤ MÁY qua chính cổng TLS này (cài APK, clone tab, khởi động lại, chụp màn…): chuyển thẳng tới cpapi 127.0.0.1:8010.
       App không cần tên miền / Cloudflare. cpapi tự kiểm phiên đăng nhập + quyền với từng máy như khi đi qua web."""
    uw = None
    try:
        if line is None: line = head + await asyncio.wait_for(reader.readuntil(b"\r\n"), 15)
        parts = line.split(b" ")
        if len(parts) != 3 or not parts[1].startswith(b"/cpapi/"):
            writer.write(b"HTTP/1.1 404 Not Found\r\nContent-Length: 0\r\nConnection: close\r\n\r\n"); await writer.drain(); return
        ur, uw = await asyncio.wait_for(asyncio.open_connection(*CPAPI_LOCAL), 5)
        uw.write(line)
        async def pipe(r, w):
            while True:
                b = await r.read(256 * 1024)
                if not b: return
                w.write(b); await w.drain()
        tasks = {asyncio.ensure_future(pipe(reader, uw)), asyncio.ensure_future(pipe(ur, writer))}
        done, pend = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)   # 1 chiều xong (cpapi trả lời xong / app đóng) → đóng cả 2
        for t in pend: t.cancel()
        for t in done:
            try: t.exception()
            except BaseException: pass
    except (ConnectionRefusedError, OSError, asyncio.TimeoutError) as e:
        if uw is None:                                        # cpapi (đèn "Cổng bảo vệ :8010") đang tắt
            try:
                body = json.dumps({"error": "Công cụ máy đang tắt trên máy chủ (cổng bảo vệ :8010) — thử lại sau ít phút."}, ensure_ascii=False).encode()
                writer.write(b"HTTP/1.1 503 Service Unavailable\r\nContent-Type: application/json; charset=utf-8\r\nConnection: close\r\n"
                             + f"Content-Length: {len(body)}\r\n\r\n".encode() + body)
                await writer.drain()
            except Exception: pass
    except Exception as e:
        log("công cụ (HTTP) lỗi:", repr(e))
    finally:
        for w in (uw, writer):
            if w is None: continue
            try: w.close()
            except Exception: pass


async def on_direct(reader, writer):
    note_direct_peer(writer)
    try: head = await asyncio.wait_for(reader.readexactly(4), 20)
    except Exception:
        try: writer.close()
        except Exception: pass
        return
    if head in HTTP_VERBS:
        try: line = head + await asyncio.wait_for(reader.readuntil(b"\r\n"), 15)
        except Exception:
            try: writer.close()
            except Exception: pass
            return
        p = line.split(b" ")
        if head == b"GET " and len(p) == 3 and p[1].split(b"?")[0] == b"/v2/stream":         # TRÌNH DUYỆT đi thẳng (WebSocket)
            try: link = await WSLink.accept(reader, writer, first=line, direct=True)
            except Exception:
                try: writer.close()
                except Exception: pass
                return
            if link: await serve_link(link)
            return
        return await http_to_cpapi(head, reader, writer, line=line)              # app gọi công cụ máy (HTTP)
    await serve_link(DirectLink(reader, writer, head))                          # app xem / điều khiển (BRS2)


async def on_ws(reader, writer):
    try: link = await WSLink.accept(reader, writer)
    except Exception:
        try: writer.close()
        except Exception: pass
        return
    if link: await serve_link(link)


# ================================================================ Chứng chỉ TLS (tự ký, app kiểm bằng mã SHA-256)
def ensure_cert():
    if not (os.path.isfile(CERT) and os.path.isfile(CKEY)):
        try:
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
        except ImportError:
            log("cài thư viện cryptography (tạo chứng chỉ)…")
            subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "cryptography"], creationflags=NOWIN)
            from cryptography import x509
            from cryptography.x509.oid import NameOID
            from cryptography.hazmat.primitives import hashes, serialization
            from cryptography.hazmat.primitives.asymmetric import ec
        k = ec.generate_private_key(ec.SECP256R1())
        nm = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "bluestream " + NODE_ID)])
        now = datetime.datetime.now(datetime.timezone.utc)
        cert = (x509.CertificateBuilder().subject_name(nm).issuer_name(nm).public_key(k.public_key())
                .serial_number(x509.random_serial_number()).not_valid_before(now - datetime.timedelta(days=1))
                .not_valid_after(now + datetime.timedelta(days=3650)).sign(k, hashes.SHA256()))
        open(CKEY, "wb").write(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        open(CERT, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
    pem = open(CERT, encoding="ascii").read()
    der = ssl.PEM_cert_to_DER_cert(pem)
    return hashlib.sha256(der).hexdigest()


# ================================================================ Báo đường nối lên Supabase (app đọc qua cloudphone_endpoint)
def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); s.connect(("8.8.8.8", 80)); ip = s.getsockname()[0]; s.close()
        return ip
    except OSError:
        return None


def public_ip():
    if C.get("STREAM_PUBLIC_IP"): return C["STREAM_PUBLIC_IP"]
    for u in ("https://api.ipify.org", "https://checkip.amazonaws.com", "https://ifconfig.me/ip"):
        try:
            ip = urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "BlueRoblox"}), timeout=8).read().decode().strip()
            if re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip): return ip
        except Exception: pass
    return None


def publish_loop(fp):
    warned = False; last = None
    while True:
        routes_write()                                    # 03/12m: sổ đường nối (không lỗi ra ngoài)
        try: _cf_turn_sync_sb()                           # 14/12c: đồng bộ cấu hình 1.1.1.1 (Cloudflare TURN) & hạn mức toàn dàn mỗi 60s
        except Exception: pass
        try:
            direct = []
            relay_now()                                   # 30/11a: vnrelay.py vừa ghi RELAY_* → dùng ngay ở vòng này
            lip, pip_ = lan_ip(), public_ip()
            if lip: direct.append({"host": lip, "port": PORT, "lan": True})
            if RELAY_DIRECT and ":" in RELAY_DIRECT:
                _rh, _rp = RELAY_DIRECT.rsplit(":", 1)
                if _rh.strip() and _rp.strip().isdigit():
                    direct.append({"host": _rh.strip(), "port": int(_rp.strip())})
            if pip_ and pip_ != lip: direct.append({"host": pip_, "port": PORT})
            stream = {"direct": direct, "cert": fp, "ws": WS_URL or None, "api": API_BASE, "v": 2,
                      "preview": 1}          # có hình xem trước trực tiếp (app chỉ bật ô xem trước khi máy chủ báo có — máy chủ cũ sẽ đá phiên điều khiển)
            wss = RELAY_WSS or web_url(pip_)
            if wss: stream["wss"] = wss       # web / iPhone đi THẲNG (play.html web-1.2 thử trước, không được thì đi "ws")
            if PCRELAY: stream["pc"] = 1      # 21/11a: máy chủ này nhận trung chuyển máy PC cho thuê (SQL v43 chỉ giao máy PC cho máy chủ có cờ này)
            if stream != {k: v for k, v in (last or {}).items() if k != "sec"}:
                log(f"đường nối: trực tiếp {', '.join(d['host'] + ':' + str(d['port']) for d in direct) or '—'}"
                    + (f" · web thẳng {wss}" if wss else "")
                    + (f" · dự phòng {WS_URL}" if WS_URL else " · (chưa có dự phòng Cloudflare STREAM_WS)"))
            sec = sec_summary()              # 04/12b: bao nhiêu máy đang lấy hình bằng màn ảo bảo mật (app chặn chụp màn không đen) → thẻ máy chủ / SQL
            if sec: stream["sec"] = sec
            if node_parked():                  # 30/11e: máy này không phải chủ của tên NODE_ID → KHÔNG ghi địa chỉ của mình đè lên máy chủ thật
                if last is not None or not warned: log(f"⛔ không báo đường nối lên web: máy khác mới là máy chủ {NODE_ID} (trùng NODE_ID — xem nhật ký cloudphoned)")
                last = None; warned = True; time.sleep(60); continue
            sb("PATCH", f"/rest/v1/cloud_nodes?id=eq.{urllib.parse.quote(NODE_ID)}", {"stream": stream}, extra={"Prefer": "return=minimal"})
            last = stream
        except urllib.error.HTTPError as e:
            if not warned: log(f"chưa báo được đường nối lên web (HTTP {e.code}) — đã chạy SQL v20 chưa?"); warned = True
        except Exception as e:
            if not warned: log("chưa báo được đường nối lên web:", e); warned = True
        time.sleep(60)


# ================================================================ ĐƯỜNG THẲNG CHO WEB / iPhone (wss://dN.<miền>:PORT/v2/stream)
# Trình duyệt chỉ nói WebSocket + chứng chỉ thật → trước đây web/iPhone luôn đi vòng Cloudflare (đo 11/11: 7,5 hình/s, bỏ 13–29 %
# khung) trong khi app đi thẳng (27 hình/s, bỏ 0 %). Giờ CHÍNH cổng phát hình của app (STREAM_PORT, modem đã mở) nhận luôn trình
# duyệt: tên dN.<miền> (bản ghi A, mây XÁM) trỏ IP nhà mạng (tự cập nhật khi IP đổi) + chứng chỉ Let's Encrypt (DNS-01 bằng mã
# Cloudflare CF_DNS_TOKEN, tự gia hạn). Trình duyệt gửi SNI dN.<miền> → chứng chỉ thật; app nối bằng IP (không SNI) → chứng chỉ tự
# ký cũ (app vẫn kiểm mã SHA-256). Chỉ báo web (stream.wss) khi có chứng chỉ, tên đã trỏ đúng IP và cổng modem đã mở (có máy ở
# ngoài mạng nối thẳng trong 7 ngày). Web thử đường thẳng trước 3,5 giây, không được thì đi Cloudflare như cũ.
# Bật lần đầu (hỏi mã Cloudflare + đồng ý điều khoản Let's Encrypt):  python bluestream.py --webdirect      Tắt: WEB_DIRECT=0
CF_TOKEN = (C.get("CF_DNS_TOKEN") or "").strip()
CF_API = (C.get("CF_API") or "https://api.cloudflare.com/client/v4").rstrip("/")
WEB_DIRECT = str(C.get("WEB_DIRECT", "1")).strip().lower() not in ("0", "off", "false", "no")
LE_AGREE = str(C.get("LE_AGREE", "")).strip() == "1"
ACME_DIR = (C.get("ACME_DIRECTORY") or "https://acme-v02.api.letsencrypt.org/directory").strip()
DOH_URL = (C.get("DOH_URL") or "https://cloudflare-dns.com/dns-query").strip()
ACME_TXT_WAIT = float(C.get("ACME_TXT_WAIT") or 10)
WEB_PROOF = 7 * 86400                # cổng modem coi là đã mở nếu có máy ngoài mạng nối thẳng trong 7 ngày


def _zone_of(h):
    p = [x for x in (h or "").split(":")[0].split(".") if x]
    n = 3 if len(p) >= 3 and len(p[-1]) == 2 and p[-2] in ("com", "net", "org", "edu", "gov", "co", "ac", "info", "biz") else 2
    return ".".join(p[-n:]).lower() if len(p) >= n else ""


ZONE = (C.get("CF_ZONE") or _zone_of(urllib.parse.urlparse(API_BASE).hostname or "") or "cloudblue.vn").strip().lower()
WEB_HOST = (C.get("WEB_DIRECT_HOST") or ("d" + (re.sub(r"\D", "", NODE_ID) or re.sub(r"[^a-z0-9-]", "", NODE_ID.lower())) + "." + ZONE)).strip().lower()
LE_DIR = os.path.join(B, "le")
LE_ACC = os.path.join(LE_DIR, "account-key.pem")
LE_KEY = os.path.join(LE_DIR, WEB_HOST + "-key.pem")
LE_CRT = os.path.join(LE_DIR, WEB_HOST + "-fullchain.pem")
WEB = {"ctx": None, "mtime": 0.0, "dns_ip": None, "dns_t": 0.0, "err": ""}


class CfError(RuntimeError):
    pass


class AcmeError(RuntimeError):
    pass


def _cf_msg(d):
    return "; ".join(f"{x.get('code')}: {x.get('message')}" for x in (d.get("errors") or []) if isinstance(x, dict))


def cf_api(method, path, body=None):
    req = urllib.request.Request(CF_API + path, method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + CF_TOKEN, "Content-Type": "application/json",
                                          "User-Agent": "CloudBlue-bluestream"})
    try:
        with urllib.request.urlopen(req, timeout=25) as r: d = json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        try: d = json.loads(e.read().decode() or "{}")
        except Exception: d = {}
        raise CfError("Cloudflare " + (_cf_msg(d) or f"HTTP {e.code}")) from None
    if not d.get("success"): raise CfError("Cloudflare " + (_cf_msg(d) or "báo lỗi"))
    return d.get("result")


_CF_Z = {}


def cf_zone():
    if ZONE not in _CF_Z:
        r = cf_api("GET", "/zones?name=" + urllib.parse.quote(ZONE))
        if not r: raise CfError(f"mã Cloudflare không thấy tên miền {ZONE} (cần quyền Zone · Zone · Read + Zone · DNS · Edit cho {ZONE})")
        _CF_Z[ZONE] = r[0]["id"]
    return _CF_Z[ZONE]


def web_dns(ip):
    """dN.<miền> → IP nhà mạng (bản ghi A, mây XÁM: trình duyệt nói thẳng với máy chủ). True = vừa đổi."""
    body = {"type": "A", "name": WEB_HOST, "content": ip, "ttl": 60, "proxied": False}
    recs = cf_api("GET", f"/zones/{cf_zone()}/dns_records?type=A&name={urllib.parse.quote(WEB_HOST)}") or []
    if recs and recs[0].get("content") == ip and not recs[0].get("proxied"): return False
    if recs: cf_api("PUT", f"/zones/{cf_zone()}/dns_records/{recs[0]['id']}", body)
    else: cf_api("POST", f"/zones/{cf_zone()}/dns_records", body)
    return True


def _b64u(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _write_private(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as f: f.write(data)
    os.replace(path + ".tmp", path)


def _ec_key(path):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    if os.path.isfile(path):
        with open(path, "rb") as f: return serialization.load_pem_private_key(f.read(), None)
    k = ec.generate_private_key(ec.SECP256R1())
    _write_private(path, k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return k


def _acme_why(d):
    errs = [d.get("error")] + [c.get("error") for c in d.get("challenges") or []]
    msg = "; ".join(f"{(e.get('type') or '').split(':')[-1]} {e.get('detail') or ''}".strip() for e in errs if isinstance(e, dict))
    if "caa" in msg.lower(): msg += f" → tên miền có bản ghi CAA chặn: thêm CAA  0 issue \"letsencrypt.org\"  cho {ZONE}"
    return msg or f"trạng thái {d.get('status')}"


class Acme:
    """ACME v2 (RFC 8555) tối giản: khoá EC P-256 (ES256), chỉ DNS-01. Chỉ cần thư viện cryptography (đã có để tạo chứng chỉ app)."""
    def __init__(self, key, directory=None):
        self.key, self.kid, self.nonce = key, None, None
        with urllib.request.urlopen(urllib.request.Request(directory or ACME_DIR, headers=self._h()), timeout=30) as r:
            self.dir = json.loads(r.read().decode())

    @staticmethod
    def _h(extra=None):
        h = {"User-Agent": "CloudBlue-bluestream/" + BS_VER}
        h.update(extra or {})
        return h

    def jwk(self):
        n = self.key.public_key().public_numbers()
        return {"crv": "P-256", "kty": "EC", "x": _b64u(n.x.to_bytes(32, "big")), "y": _b64u(n.y.to_bytes(32, "big"))}

    def thumbprint(self):                # RFC 7638: các khoá bắt buộc, xếp theo tên, không khoảng trắng
        return _b64u(hashlib.sha256(json.dumps(self.jwk(), sort_keys=True, separators=(",", ":")).encode()).digest())

    def _new_nonce(self):
        with urllib.request.urlopen(urllib.request.Request(self.dir["newNonce"], method="HEAD", headers=self._h()), timeout=30) as r:
            return r.headers["Replay-Nonce"]

    def post(self, url, payload):
        """payload None = POST-as-GET. Trả (headers, bytes)."""
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import ec
        from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
        for tries in range(4):
            nonce, self.nonce = (self.nonce or self._new_nonce()), None
            prot = {"alg": "ES256", "nonce": nonce, "url": url}
            if self.kid: prot["kid"] = self.kid
            else: prot["jwk"] = self.jwk()
            p64 = "" if payload is None else _b64u(json.dumps(payload).encode())
            h64 = _b64u(json.dumps(prot).encode())
            r_, s_ = decode_dss_signature(self.key.sign(f"{h64}.{p64}".encode(), ec.ECDSA(hashes.SHA256())))
            body = json.dumps({"protected": h64, "payload": p64, "signature": _b64u(r_.to_bytes(32, "big") + s_.to_bytes(32, "big"))}).encode()
            req = urllib.request.Request(url, data=body, method="POST", headers=self._h({"Content-Type": "application/jose+json"}))
            try:
                with urllib.request.urlopen(req, timeout=40) as r:
                    self.nonce = r.headers.get("Replay-Nonce")
                    return r.headers, r.read()
            except urllib.error.HTTPError as e:
                self.nonce = e.headers.get("Replay-Nonce")
                raw = e.read()
                try: err = json.loads(raw.decode() or "{}")
                except Exception: err = {}
                if str(err.get("type", "")).endswith(":badNonce") and tries < 3: continue
                raise AcmeError(f"Let's Encrypt {e.code}: {err.get('detail') or raw[:200]!r}") from None
        raise AcmeError("Let's Encrypt: mã dùng một lần (nonce) sai liên tục")

    def get(self, url):
        return json.loads(self.post(url, None)[1].decode() or "{}")

    def poll(self, url, ok, bad=("invalid",), timeout=120):
        t0 = time.time()
        while True:
            d = self.get(url)
            if d.get("status") in ok: return d
            if d.get("status") in bad: raise AcmeError("Let's Encrypt từ chối: " + _acme_why(d))
            if time.time() - t0 > timeout: raise AcmeError(f"Let's Encrypt: chờ quá {timeout} giây (trạng thái {d.get('status')})")
            time.sleep(3)


def _wait_txt(name, val):
    """Chờ bản ghi TXT hiện trên DNS công cộng (DoH), rồi chờ thêm cho mọi máy chủ tên của Cloudflare."""
    t0 = time.time()
    while time.time() - t0 < 90:
        try:
            u = f"{DOH_URL}?name={urllib.parse.quote(name)}&type=TXT"
            with urllib.request.urlopen(urllib.request.Request(u, headers={"Accept": "application/dns-json"}), timeout=10) as r:
                d = json.loads(r.read().decode() or "{}")
            if any(val in str(x.get("data", "")) for x in d.get("Answer") or []): break
        except Exception:
            pass
        time.sleep(4)
    time.sleep(ACME_TXT_WAIT)


def le_issue():
    """Xin chứng chỉ Let's Encrypt cho WEB_HOST (DNS-01: bản ghi TXT tạm qua mã Cloudflare) → le/<tên>-fullchain.pem + -key.pem."""
    from cryptography import x509
    from cryptography.x509.oid import NameOID
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    if not LE_AGREE: raise AcmeError("chưa đồng ý điều khoản Let's Encrypt — chạy 1 lần: python bluestream.py --webdirect")
    a = Acme(_ec_key(LE_ACC))
    h, _ = a.post(a.dir["newAccount"], {"termsOfServiceAgreed": True})
    a.kid = h["Location"]
    h, b = a.post(a.dir["newOrder"], {"identifiers": [{"type": "dns", "value": WEB_HOST}]})
    order_url, order = h["Location"], json.loads(b.decode())
    made = []                                        # bản ghi TXT tạm → xoá sau cùng
    try:
        todo = []
        for az_url in order.get("authorizations") or []:
            az = a.get(az_url)
            if az.get("status") == "valid": continue
            ch = next((c for c in az.get("challenges") or [] if c.get("type") == "dns-01"), None)
            if not ch: raise AcmeError("Let's Encrypt không cho kiểu xác minh DNS-01")
            name = "_acme-challenge." + az["identifier"]["value"]
            val = _b64u(hashlib.sha256(f"{ch['token']}.{a.thumbprint()}".encode()).digest())
            made.append(cf_api("POST", f"/zones/{cf_zone()}/dns_records", {"type": "TXT", "name": name, "content": val, "ttl": 60})["id"])
            todo.append((az_url, ch, name, val))
        for az_url, ch, name, val in todo:
            _wait_txt(name, val)
            a.post(ch["url"], {})
            a.poll(az_url, ok=("valid",), bad=("invalid", "deactivated", "expired", "revoked"))
        a.poll(order_url, ok=("ready", "valid"))
        k = rsa.generate_private_key(public_exponent=65537, key_size=2048)       # RSA: chuỗi R1x → ISRG Root X1, máy / trình duyệt cũ cũng tin
        csr = (x509.CertificateSigningRequestBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, WEB_HOST)]))
               .add_extension(x509.SubjectAlternativeName([x509.DNSName(WEB_HOST)]), critical=False).sign(k, hashes.SHA256()))
        a.post(order["finalize"], {"csr": _b64u(csr.public_bytes(serialization.Encoding.DER))})
        done = a.poll(order_url, ok=("valid",))
        pem = a.post(done["certificate"], None)[1]
        if b"BEGIN CERTIFICATE" not in pem: raise AcmeError("Let's Encrypt trả về chứng chỉ không đọc được")
        _write_private(LE_KEY, k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
        _write_private(LE_CRT, pem)
    finally:
        for rid in made:
            try: cf_api("DELETE", f"/zones/{cf_zone()}/dns_records/{rid}")
            except Exception: pass


def le_cert_days():
    """(ngày còn lại, tổng số ngày) của chứng chỉ đường thẳng web; None = chưa có / hỏng / sai tên."""
    try:
        from cryptography import x509
        with open(LE_CRT, "rb") as f: c = x509.load_pem_x509_certificate(f.read())
        names = [n.lower() for n in c.extensions.get_extension_for_class(x509.SubjectAlternativeName).value.get_values_for_type(x509.DNSName)]
        if WEB_HOST not in names: return None
        utc = datetime.timezone.utc
        na = getattr(c, "not_valid_after_utc", None) or c.not_valid_after.replace(tzinfo=utc)
        nb = getattr(c, "not_valid_before_utc", None) or c.not_valid_before.replace(tzinfo=utc)
        return (na - datetime.datetime.now(utc)).total_seconds() / 86400, (na - nb).total_seconds() / 86400
    except Exception:
        return None


def le_need_renew():
    d = le_cert_days()
    return d is None or d[0] < max(2.0, min(30.0, d[1] / 3))


def web_ctx_load():
    """Nạp (lại) chứng chỉ thật cho SNI dN.<miền>; file đang ghi dở / hỏng / hết hạn → giữ bản đang dùng."""
    try: m = os.path.getmtime(LE_CRT)
    except OSError: return WEB["ctx"]
    if WEB["ctx"] is not None and m == WEB["mtime"]: return WEB["ctx"]
    d = le_cert_days()
    if not d or d[0] <= 0: return WEB["ctx"]
    try:
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.load_cert_chain(LE_CRT, LE_KEY)
    except (OSError, ssl.SSLError):
        return WEB["ctx"]
    WEB["ctx"], WEB["mtime"] = ctx, m
    return ctx


def sni_pick(sslobj, name, ctx):
    """Trình duyệt hỏi dN.<miền> → chứng chỉ Let's Encrypt; còn lại (app nối bằng IP, không SNI) → chứng chỉ tự ký app đã biết mã."""
    if name and WEB["ctx"] is not None and name.lower().rstrip(".") == WEB_HOST:
        sslobj.context = WEB["ctx"]


def web_url(pip_=None):
    """wss://dN.<miền>:PORT/v2/stream khi đường thẳng web dùng được — None thì web đi Cloudflare như cũ."""
    if not (WEB_DIRECT and CF_TOKEN) or WEB["ctx"] is None or not WEB["dns_ip"]: return None
    if pip_ and pip_ != WEB["dns_ip"]: return None                        # IP nhà mạng vừa đổi, tên chưa trỏ lại
    if time.time() - _direct_ok_t > WEB_PROOF: return None               # chưa chắc cổng modem đã mở
    return f"wss://{WEB_HOST}:{PORT}/v2/stream"


def web_direct_loop():
    """15 phút / lần: IP nhà mạng đổi → trỏ lại dN.<miền>; chứng chỉ sắp hết (còn < 1/3) → xin mới. Lỗi → lùi 30 phút … 12 giờ."""
    fails = 0
    while True:
        wait = 900
        try:
            ip = public_ip()
            if ip and (ip != WEB["dns_ip"] or time.time() - WEB["dns_t"] > 6 * 3600):
                if web_dns(ip): log(f"đường thẳng web: {WEB_HOST} → {ip} (mây xám)")
                WEB["dns_ip"], WEB["dns_t"] = ip, time.time()
            if le_need_renew():
                if not LE_AGREE: raise AcmeError("chưa đồng ý điều khoản Let's Encrypt — chạy 1 lần: python bluestream.py --webdirect")
                log(f"đường thẳng web: xin chứng chỉ Let's Encrypt cho {WEB_HOST}…")
                le_issue()
                d = le_cert_days()
                log(f"đường thẳng web: ✓ chứng chỉ {WEB_HOST} còn {int(d[0]) if d else '?'} ngày")
            web_ctx_load()
            fails, WEB["err"] = 0, ""
        except Exception as e:
            fails += 1; wait = min(12 * 3600, 1800 * 2 ** (fails - 1))
            if str(e) != WEB["err"]: log(f"đường thẳng web: ✗ {e} — thử lại sau {wait // 60} phút")
            WEB["err"] = str(e)
        time.sleep(wait)


def set_conf(key, val):
    """Ghi KEY=giá trị vào cloudphone.conf (giữ nguyên các dòng khác)."""
    f = os.path.join(B, "cloudphone.conf")
    try:
        with open(f, encoding="utf-8-sig") as fh: lines = fh.read().splitlines()
    except FileNotFoundError:
        lines = []
    out, done = [], False
    for ln in lines:
        if not ln.lstrip().startswith("#") and ln.split("=", 1)[0].strip() == key:
            if not done: out.append(f"{key}={val}"); done = True
            continue
        out.append(ln)
    if not done: out.append(f"{key}={val}")
    with open(f + ".tmp", "w", encoding="utf-8") as fh: fh.write("\n".join(out) + "\n")
    os.replace(f + ".tmp", f)


def cmd_webdirect():
    """Bật / kiểm đường thẳng cho web + iPhone trên máy chủ này (PowerShell Admin, chạy tay): mã Cloudflare → điều khoản Let's
       Encrypt (người dùng tự gõ đồng ý) → trỏ dN.<miền> → xin chứng chỉ → nhắc mở cổng modem. Đã bật rồi thì chỉ kiểm."""
    global CF_TOKEN, LE_AGREE
    import getpass
    print(f"ĐƯỜNG THẲNG CHO WEB / iPhone — máy chủ {NODE_ID}: wss://{WEB_HOST}:{PORT}/v2/stream", flush=True)
    if not WEB_DIRECT: print("Đang tắt (WEB_DIRECT=0 trong cloudphone.conf) — xoá dòng đó để bật."); return 0
    if not CF_TOKEN or "--ma-moi" in sys.argv:
        print(f"Cần 1 mã Cloudflare (API Token) quyền Zone · DNS · Edit + Zone · Zone · Read cho {ZONE} — cách tạo: tài liệu, Bước 2.")
        print("Dán mã rồi bấm Enter. Mã KHÔNG hiện ra khi dán (bình thường). Enter trống = bỏ qua.", flush=True)
        try: tok = getpass.getpass("Mã Cloudflare: ").strip()
        except (EOFError, KeyboardInterrupt): tok = ""
        if not tok: print("→ Bỏ qua: web vẫn đi Cloudflare như cũ."); return 1
        CF_TOKEN = tok; _CF_Z.clear()
    try:
        cf_zone(); print(f"✓ Mã Cloudflare dùng được cho {ZONE}")
    except Exception as e:
        print(f"✗ Mã Cloudflare chưa dùng được: {e}")
        print("   Tạo lại mã theo Bước 2 rồi chạy lại:  python bluestream.py --webdirect --ma-moi"); return 2
    if (C.get("CF_DNS_TOKEN") or "").strip() != CF_TOKEN: set_conf("CF_DNS_TOKEN", CF_TOKEN)
    if not LE_AGREE:
        print("Chứng chỉ HTTPS miễn phí do Let's Encrypt cấp. Điều khoản: https://letsencrypt.org/repository/")
        try: ans = input("Gõ  dong y  rồi Enter nếu bạn đồng ý (Enter trống = bỏ qua): ").strip().lower()
        except (EOFError, KeyboardInterrupt): ans = ""
        if ans not in ("dong y", "đồng ý", "dongy", "dong ý", "đồng y"): print("→ Chưa đồng ý: chưa bật đường thẳng web."); return 3
        set_conf("LE_AGREE", "1"); LE_AGREE = True
    ip = public_ip()
    if not ip: print("✗ Không lấy được IP nhà mạng — máy có vào được Internet không?"); return 4
    try: print(f"✓ {WEB_HOST} → {ip} (mây xám)" + ("" if web_dns(ip) else " — đã đúng từ trước"))
    except Exception as e: print(f"✗ Trỏ tên {WEB_HOST} lỗi: {e}"); return 5
    if le_need_renew():
        print("Đang xin chứng chỉ Let's Encrypt (thường 30–90 giây)…", flush=True)
        try: le_issue()
        except Exception as e: print(f"✗ Xin chứng chỉ lỗi: {e}"); return 6
    d = le_cert_days()
    print(f"✓ Chứng chỉ {WEB_HOST} còn {int(d[0])} ngày (máy chủ tự gia hạn)" if d else "✗ Chứng chỉ chưa dùng được")
    lip = lan_ip() or "?"
    if time.time() - _direct_ok_t < WEB_PROOF: print(f"✓ Cổng modem TCP {PORT} đã mở (đã có máy ở ngoài mạng nối thẳng)")
    else: print(f"⚠ Chưa thấy máy ở ngoài mạng nối thẳng vào cổng {PORT}: mở cổng modem TCP {PORT} → {lip} (web tự đi thẳng khi cổng mở)")
    print(f"MODEM: TCP {PORT} -> {lip}")
    return 0 if d else 7


def firewall():
    if not WIN: return
    nm = "BlueRoblox Stream TCP"
    subprocess.run(["netsh", "advfirewall", "firewall", "delete", "rule", f"name={nm}"], capture_output=True, creationflags=NOWIN)
    subprocess.run(["netsh", "advfirewall", "firewall", "add", "rule", f"name={nm}", "dir=in", "action=allow", "protocol=TCP",
                    f"localport={PORT}"], capture_output=True, creationflags=NOWIN)


# ================================================================ UPnP-IGD: máy chủ TỰ MỞ CỔNG TCP PORT trên modem
# Trước đây admin mỗi máy chủ phải vào trang modem (FPT…) mở cổng bằng tay — máy nào chưa mở thì khách phải đi đường hầm
# Cloudflare (chậm). Giờ máy chủ tự xin modem: SSDP tìm modem → đọc mô tả thiết bị → AddPortMapping TCP PORT → IP LAN:PORT.
# Làm lúc chạy + mỗi 30 phút (gia hạn, modem khởi động lại, máy đổi IP LAN: cổng cũ mang tên "CloudBlue <NODE_ID>" tự xoá rồi mở lại).
# Nhật ký chỉ ghi khi kết quả đổi ("UPnP: ✓ …" / "UPnP: ✗ …"). Tắt: UPNP=0 trong cloudphone.conf.
# Thử tay (không chạy máy chủ):  python bluestream.py --upnp
UPNP = (not may_chinh(C)) and str(C.get("UPNP", "1")).strip().lower() not in ("0", "off", "false", "no")
UPNP_EVERY = 30 * 60                 # mở được → làm lại sau 30 phút
UPNP_RETRY = 120                     # chưa được → thử lại sau 2, 4, 8, 16 phút… (tối đa 30) — mới bật máy, modem đang khởi động lại
UPNP_BUDGET = 18.0                   # 1 lần thử tối đa ~18 giây (mỗi lần gọi modem ≤ 4 giây)
SSDP_ADDR = ("239.255.255.250", 1900)
SSDP_ST = ("urn:schemas-upnp-org:device:InternetGatewayDevice:1", "urn:schemas-upnp-org:device:InternetGatewayDevice:2",
           "urn:schemas-upnp-org:service:WANIPConnection:1", "urn:schemas-upnp-org:service:WANPPPConnection:1")
UPNP_NO_ANSWER = "modem không trả lời UPnP (UPnP đang tắt trên modem hoặc modem không hỗ trợ) — mở cổng bằng tay trong trang modem"
_UPNP_NAT = ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10")
_UPNP_HTTP = urllib.request.build_opener(urllib.request.ProxyHandler({}))     # nói thẳng với modem: proxy hệ thống không xen vào


class UpnpFault(Exception):
    """Modem báo lỗi / không trả lời. code = mã lỗi UPnP (718 = cổng đã có người giữ, 725…) hoặc None (mạng, HTTP)."""
    def __init__(self, code, desc):
        super().__init__(f"lỗi {code} {desc}" if code else desc); self.code, self.desc = code, desc


def _upnp_why(e):
    r = getattr(e, "reason", None) if isinstance(e, urllib.error.URLError) else None
    if isinstance(e, (socket.timeout, TimeoutError)) or isinstance(r, (socket.timeout, TimeoutError)): return "hết giờ chờ modem"
    if isinstance(e, ConnectionRefusedError) or isinstance(r, ConnectionRefusedError): return "modem từ chối kết nối"
    return str(r or e) or e.__class__.__name__


def _ip4(s):
    """'1.2.3.4' → IPv4Address · rỗng / 0.0.0.0 / sai → None."""
    import ipaddress
    try: a = ipaddress.IPv4Address(str(s or "").strip())
    except ValueError: return None
    return None if a.is_unspecified else a


def _upnp_http(url, deadline, data=None, headers=None):
    """GET (data=None) / POST tới modem → (mã HTTP, nội dung ≤ 256 KB). Mỗi lần chờ ≤ 4 giây và không quá `deadline`.
       HTTP 500 (lỗi SOAP) vẫn trả nội dung để đọc errorCode."""
    left = deadline - time.monotonic()
    if left < 0.1: raise TimeoutError("hết giờ")
    h = {"User-Agent": "CloudBlue UPnP/1.1"}; h.update(headers or {})
    req = urllib.request.Request(url, data=data, headers=h, method="GET" if data is None else "POST")
    try:
        with _UPNP_HTTP.open(req, timeout=min(4.0, left)) as r: return r.status, r.read(262144)
    except urllib.error.HTTPError as e:
        try: return e.code, e.read(262144)
        except Exception: return e.code, b""
        finally: e.close()


def _xml_vals(b):
    """Mọi phần tử lá của 1 trả lời XML → {tên bỏ namespace: chữ}. XML hỏng (modem rẻ tiền) → dò bằng regex."""
    b = (b or b"").strip(b" \t\r\n\x00"); out = {}
    if b"<!DOCTYPE" not in b and b"<!ENTITY" not in b:
        try:
            for el in ET.fromstring(b).iter():
                if len(el) == 0 and isinstance(el.tag, str): out.setdefault(el.tag.rsplit("}", 1)[-1], (el.text or "").strip())
            return out
        except ET.ParseError: pass
    for k, v in re.findall(r"<(?:[\w.-]+:)?([\w.-]+)(?:\s[^<>]*)?>([^<]*)</", b.decode("utf-8", "replace")):
        out.setdefault(k, v.strip().replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"').replace("&apos;", "'").replace("&amp;", "&"))
    return out


def ssdp_find(lan=None, target=SSDP_ADDR, wait=2.5):
    """Tìm modem UPnP: M-SEARCH (4 loại ST) tới `target` (mặc định nhóm multicast SSDP; thử nghiệm: modem giả unicast), gửi qua
       ĐÚNG card mạng LAN `lan` (máy giả lập có nhiều card ảo), gom các LOCATION (URL mô tả thiết bị) trong `wait` giây."""
    locs = []
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    try:
        if lan:
            try: s.bind((lan, 0))
            except OSError: pass                                  # IP vừa đổi… → để hệ điều hành tự chọn card
            try: s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(lan))
            except OSError: pass
        try: s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        except OSError: pass
        for st in SSDP_ST:
            try: s.sendto(f'M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: "ssdp:discover"\r\nMX: 2\r\nST: {st}\r\n\r\n'.encode(), target)
            except OSError: pass
        end = time.monotonic() + wait
        while len(locs) < 16:
            left = end - time.monotonic()
            if left <= 0: break
            s.settimeout(left)
            try: data, _ = s.recvfrom(8192)
            except socket.timeout: break
            except ConnectionResetError: continue                 # Windows: ICMP "cổng đóng" của lần gửi trước — bỏ qua
            except OSError: break
            m = re.search(rb"(?im)^location[ \t]*:[ \t]*(\S+)", data)
            loc = m.group(1).decode("latin-1") if m else ""
            if loc.lower().startswith("http://") and loc not in locs: locs.append(loc)
    finally:
        s.close()
    return locs


def igd_services(xml, location):
    """Mô tả thiết bị UPnP → [(serviceType, controlURL tuyệt đối)] các dịch vụ WANIPConnection / WANPPPConnection theo thứ tự trong file
       (không phụ thuộc namespace, thiết bị lồng nhau bao nhiêu tầng cũng được; controlURL tương đối → ghép với URLBase hoặc `location`)."""
    xml = (xml or b"").strip(b" \t\r\n\x00"); base, found = "", []
    try:
        if b"<!DOCTYPE" in xml or b"<!ENTITY" in xml: raise ET.ParseError("DTD")
        root = ET.fromstring(xml)
        ln = lambda e: e.tag.rsplit("}", 1)[-1] if isinstance(e.tag, str) else ""
        for e in root:
            if ln(e) == "URLBase": base = (e.text or "").strip()
        for e in root.iter():
            if ln(e) == "service":
                f = {ln(c): (c.text or "").strip() for c in e}
                found.append((f.get("serviceType", ""), f.get("controlURL", "")))
    except ET.ParseError:                                         # XML hỏng (VD dấu "&" trần trong tên modem) → dò bằng regex
        t = xml.decode("utf-8", "replace")
        tag = lambda n: r"<(?:[\w.-]+:)?" + n + r"\b[^>]*>\s*([^<]*?)\s*</"
        m = re.search(tag("URLBase"), t); base = m.group(1) if m else ""
        for blk in re.findall(r"<(?:[\w.-]+:)?service\b[^>]*>(.*?)</(?:[\w.-]+:)?service\s*>", t, re.S):
            a, c = re.search(tag("serviceType"), blk), re.search(tag("controlURL"), blk)
            found.append((a.group(1) if a else "", c.group(1) if c else ""))
    return [(st, urllib.parse.urljoin(base or location, ctl)) for st, ctl in found
            if ctl and ("WANIPConnection" in st or "WANPPPConnection" in st)]


def upnp_soap(ctl, st, action, args=(), deadline=None):
    """Gọi lệnh SOAP `action` của dịch vụ `st` tại `ctl` → {tên: giá trị} modem trả về. Lỗi (HTTP 500 + errorCode / mạng) → UpnpFault."""
    deadline = deadline or time.monotonic() + 4
    x = lambda v: str(v).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")
    body = ('<?xml version="1.0"?>\r\n<s:Envelope xmlns:s="http://schemas.xmlsoap.org/soap/envelope/" '
            's:encodingStyle="http://schemas.xmlsoap.org/soap/encoding/"><s:Body>'
            f'<u:{action} xmlns:u="{x(st)}">' + "".join(f"<{k}>{x(v)}</{k}>" for k, v in args)
            + f"</u:{action}></s:Body></s:Envelope>\r\n").encode("utf-8")
    try: code, resp = _upnp_http(ctl, deadline, body, {"Content-Type": 'text/xml; charset="utf-8"', "SOAPAction": f'"{st}#{action}"'})
    except Exception as e: raise UpnpFault(None, _upnp_why(e))
    v = _xml_vals(resp)
    if code == 200 and "errorCode" not in v: return v
    ec = v.get("errorCode", "")
    raise UpnpFault(int(ec) if ec.isdigit() else None, v.get("errorDescription") or f"HTTP {code}")


def _upnp_nat_warn(ext, pub):
    """IP ngoài của modem là IP nội bộ / CGNAT, hoặc khác IP ra Internet → phía trên còn 1 lớp NAT: mở cổng trên modem không đủ."""
    import ipaddress
    a = _ip4(ext)
    if not a: return ""
    if a in ipaddress.IPv4Network("100.64.0.0/10"):
        return (f"⚠ IP modem {a} là IP dùng chung của nhà mạng (CGNAT) — nhà mạng NAT thêm 1 lớp nên mở cổng trên modem KHÔNG giúp "
                "khách nối thẳng được: cần xin nhà mạng IP công khai (IP public / IP tĩnh)")
    if any(a in ipaddress.IPv4Network(n) for n in _UPNP_NAT):
        return (f"⚠ IP modem {a} là IP nội bộ — phía trên còn 1 lớp NAT nữa (nhà mạng, hoặc modem/router khác) nên mở cổng ở đây KHÔNG "
                "giúp khách nối thẳng được: cần IP công khai từ nhà mạng (hoặc chuyển thiết bị phía trên sang bridge)")
    p = _ip4(pub)
    if p and p != a:
        return (f"⚠ IP modem {a} khác IP ra Internet {p} — mạng còn đi qua 1 lớp NAT nữa của nhà mạng nên mở cổng KHÔNG giúp khách "
                "nối thẳng được: cần xin nhà mạng IP công khai")
    return ""


def upnp_open(port=None, lan=None, ssdp=None, wait=2.5, pub=None, proto="TCP"):
    """Mở cổng TCP `port` (mặc định PORT) trên modem → `lan` (mặc định lan_ip()):port bằng UPnP-IGD → (ok, thông báo tiếng Việt).
       ssdp: nơi gửi M-SEARCH (mặc định 239.255.255.250:1900; thử nghiệm: modem giả) · pub: IP công khai để so với IP modem
       (None = tự hỏi public_ip() song song, "" = không so). KHÔNG BAO GIỜ ném lỗi; cả lần thử ≤ ~18 giây."""
    try:
        return _upnp_open(int(port or PORT), lan or lan_ip(), ssdp or SSDP_ADDR, wait, pub, proto)
    except Exception as e:
        return False, f"lỗi UPnP: {e!r}"


def _upnp_open(port, lan, target, wait, pub, proto="TCP"):
    if not lan: return False, "không biết IP mạng LAN của máy này (chưa nối mạng?) — chưa mở được cổng bằng UPnP"
    deadline = time.monotonic() + UPNP_BUDGET
    got, th = {"pub": pub}, None
    if pub is None:                                               # hỏi IP công khai song song lúc chờ modem trả lời
        def ask():
            try: got["pub"] = public_ip()
            except Exception: pass
        th = threading.Thread(target=ask, daemon=True); th.start()
    locs = ssdp_find(lan, target, wait)
    if not locs: return False, UPNP_NO_ANSWER
    svcs, errs = [], []
    for loc in locs[:6]:
        if svcs and time.monotonic() > deadline - 8: break         # để dành thời gian cho lệnh mở cổng
        try:
            code, xml = _upnp_http(loc, deadline)
            if code != 200: raise ValueError(f"HTTP {code}")
            svcs += [sv for sv in igd_services(xml, loc) if sv not in svcs]
        except Exception as e:
            errs.append(f"{urllib.parse.urlsplit(loc).netloc}: {_upnp_why(e)}")
    if not svcs:
        why = errs[0] if errs else "không có dịch vụ mở cổng WANIPConnection / WANPPPConnection"
        return False, f"modem trả lời UPnP nhưng không dùng được ({why}) — mở cổng bằng tay trong trang modem"
    # modem nhà mạng hay có nhiều đường WAN (Internet, quản lý TR-069, IPTV…) → chọn đường có IP Internet thật
    best, rank, ext = svcs[0], -1, ""
    for i, sv in enumerate(svcs[:4]):
        if i and time.monotonic() > deadline - 8: break
        try: ip = upnp_soap(sv[1], sv[0], "GetExternalIPAddress", (), deadline).get("NewExternalIPAddress", "")
        except UpnpFault: ip = ""
        a = _ip4(ip); r = 0 if not a else 2 if a.is_global else 1
        if r > rank: best, rank, ext = sv, r, (str(a) if a else "")
        if r == 2: break
    st, ctl = best
    me = f"CloudBlue {NODE_ID}"
    key = (("NewRemoteHost", ""), ("NewExternalPort", port), ("NewProtocol", proto))

    def add():
        """Hạn 0 (vĩnh viễn); modem không nhận (lỗi khác 718) → thử lại 1 lần hạn 7200 giây (vẫn được gia hạn mỗi 30 phút)."""
        f = None
        for lease in (0, 7200):
            try:
                upnp_soap(ctl, st, "AddPortMapping", key + (("NewInternalPort", port), ("NewInternalClient", lan), ("NewEnabled", 1),
                                                           ("NewPortMappingDescription", me), ("NewLeaseDuration", lease)), deadline)
                return None
            except UpnpFault as e:
                f = e
                if e.code == 718: break
        return f

    f = add()
    if f:                                                         # cổng đã có người giữ? → hỏi modem cổng đang chuyển tới đâu
        try: cur = upnp_soap(ctl, st, "GetSpecificPortMappingEntry", key, deadline)
        except UpnpFault: cur = {}
        who, desc = cur.get("NewInternalClient", "").strip(), cur.get("NewPortMappingDescription", "").strip()
        iport, lease = cur.get("NewInternalPort", "").strip(), cur.get("NewLeaseDuration", "").strip()
        on = cur.get("NewEnabled", "1").strip().lower() not in ("0", "false")
        here = bool(who) and (who == lan or _ip4(who) is not None and _ip4(who) == _ip4(lan))
        if here and on and iport in ("", str(port)) and not (desc == me and lease.isdigit() and 0 < int(lease) < UPNP_EVERY + 300):
            f = None                                              # đã chuyển đúng về máy này (mở tay / lần trước) → xong
        elif who and desc == me:                                  # cổng của chính máy chủ này nhưng IP LAN cũ / sắp hết hạn → xoá, mở lại
            try: upnp_soap(ctl, st, "DeletePortMapping", key, deadline)
            except UpnpFault: pass
            f = add()
        elif here:
            return False, (f"cổng {proto} {port} trên modem chuyển về máy này nhưng sai ({who}:{iport or '?'}{'' if on else ', đang tắt'}) "
                           f"— sửa trong trang modem: {proto} {port} → {lan}:{port}")
        elif who:
            return False, f"cổng {proto} {port} trên modem đang chuyển tới máy khác ({who}{' · ' + desc[:40] if desc else ''}) — sửa trong trang modem"
        elif f.code == 718:
            return False, (f"cổng {proto} {port} trên modem đã bị chiếm (modem không cho biết chuyển tới máy nào — có thể đã mở tay) "
                           f"— kiểm tra trang modem: {proto} {port} phải chuyển tới {lan}:{port}")
    if f: return False, f"không mở được cổng {proto} {port} qua UPnP ({f}) — mở cổng bằng tay trong trang modem"
    a = _ip4(ext)
    if th and a and a.is_global: th.join(max(0.0, min(6.0, deadline - time.monotonic())))
    w = _upnp_nat_warn(ext, got.get("pub"))
    return True, f"đã mở cổng {proto} {port} → {lan}:{port}" + (f" · IP modem {ext}" if ext else "") + (f" · {w}" if w else "")


def upnp_loop():
    """Luồng nền (main): mở cổng lúc chạy + mỗi 30 phút; chưa được thì thử lại sớm hơn. Nhật ký chỉ ghi khi kết quả đổi. Không bao giờ ném lỗi."""
    if may_chinh(C) or not UPNP: return
    last, fails, ulast = None, 0, None
    while True:
        try: ok, msg = upnp_open()
        except Exception as e: ok, msg = False, f"lỗi UPnP: {e!r}"
        if (ok, msg) != last:
            log(("UPnP: ✓ " if ok else "UPnP: ✗ ") + str(msg)); last = (ok, msg)
        if RTC_ON:                                        # 06/12a: cổng UDP của đường WebRTC (khách 4G nối thẳng không cần đục lỗ)
            try: uok, umsg = upnp_open(port=RTC_UDP_PORT, proto="UDP")
            except Exception as e: uok, umsg = False, f"lỗi UPnP: {e!r}"
            if (uok, umsg) != ulast:
                log(("UPnP UDP: ✓ " if uok else "UPnP UDP: ✗ ") + str(umsg)); ulast = (uok, umsg)
        fails = 0 if ok else fails + 1
        time.sleep(UPNP_EVERY if ok else min(UPNP_EVERY, UPNP_RETRY * 2 ** min(fails - 1, 10)))


def upnp_cli():
    """python bluestream.py --upnp → thử mở cổng PORT trên modem 1 lần (KHÔNG chạy máy chủ), in kết quả. Trả 0 = mở được."""
    print(f"== UPnP: mở cổng TCP {PORT} trên modem về máy chủ {NODE_ID}" + ("" if UPNP else "   (UPNP=0: máy chủ sẽ KHÔNG tự mở cổng)"))
    lip = lan_ip(); print("  IP LAN máy này:", lip or "? (chưa nối mạng)")
    pip_ = public_ip(); print("  IP công khai:  ", pip_ or "? (không hỏi được)")
    ok, msg = upnp_open(lan=lip, pub=pip_ or "")
    print(("  ✓ " if ok else "  ✗ ") + msg)
    if not ok and lip: print(f"  → mở tay: trang modem (thường http://192.168.1.1) → NAT / Port Forwarding: TCP {PORT} → {lip}:{PORT}")
    return 0 if ok else 1


# ================================================================ KIỂM ĐƯỜNG NỐI THẲNG:  python bluestream.py --netcheck [--fix]
# In: IP LAN · IP công khai · IP WAN của modem (phát hiện CGNAT / 2 lớp NAT) · cổng modem đang chuyển · phiên gần đây đi thẳng hay
# vòng Cloudflare. --fix: cổng hiện tại KHÔNG mở được bằng UPnP (VD 8193 "đã bị chiếm" bởi luật mở tay trỏ sai máy) → tìm cổng trống
# khác, mở bằng UPnP, ghi STREAM_PORT mới vào cloudphone.conf (bản cũ .bak) và in dòng NEWPORT=… (ketnoi.py khởi động lại phát hình).
NET_PORTS = (8195, 8196, 8197, 8198, 8199, 8291, 8293, 8295, 8297, 8299, 18195, 18197, 18199)


def _port_free(port):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("0.0.0.0", int(port))); return True
    except OSError:
        return False
    finally:
        s.close()


def igd_info(lan, target=None, wait=2.5):
    """Modem UPnP → (serviceType, controlURL, IP WAN của modem) · không dùng được → (None, None, lý do)."""
    deadline = time.monotonic() + UPNP_BUDGET
    locs = ssdp_find(lan, target or SSDP_ADDR, wait)
    if not locs: return None, None, UPNP_NO_ANSWER
    svcs = []
    for loc in locs[:6]:
        try:
            code, xml = _upnp_http(loc, deadline)
            if code == 200: svcs += [sv for sv in igd_services(xml, loc) if sv not in svcs]
        except Exception:
            pass
    if not svcs: return None, None, "modem trả lời UPnP nhưng không có dịch vụ mở cổng"
    best, rank, ext = svcs[0], -1, ""
    for sv in svcs[:4]:
        try: ip = upnp_soap(sv[1], sv[0], "GetExternalIPAddress", (), deadline).get("NewExternalIPAddress", "")
        except UpnpFault: ip = ""
        a = _ip4(ip); r = 0 if not a else 2 if a.is_global else 1
        if r > rank: best, rank, ext = sv, r, (str(a) if a else "")
        if r == 2: break
    return best[0], best[1], ext


def igd_mappings(st, ctl, limit=64):
    """Các cổng modem CHO XEM (cổng mở tay trong trang modem thường bị giấu) → [dict]."""
    out, deadline = [], time.monotonic() + 15
    for i in range(limit):
        try: out.append(upnp_soap(ctl, st, "GetGenericPortMappingEntry", (("NewPortMappingIndex", i),), deadline))
        except UpnpFault: break
    return out


def set_conf(key, val, path=None):
    """Sửa / thêm 1 dòng KHOÁ=GIÁ_TRỊ trong cloudphone.conf tại chỗ (giữ BOM, CRLF, các dòng khác; bỏ dòng trùng; bản cũ .bak)."""
    f = path or os.path.join(B, "cloudphone.conf")
    data = open(f, "rb").read() if os.path.isfile(f) else b""
    bom = data[:3] == b"\xef\xbb\xbf"; raw = data[3 if bom else 0:].decode("utf-8", errors="replace")
    nl = "\r\n" if "\r\n" in raw else "\n"; lines, done = [], False
    for ln in raw.splitlines():
        if "=" in ln and not ln.lstrip().startswith("#") and ln.split("=", 1)[0].strip() == key:
            if done: continue
            ln = f"{key}={val}"; done = True
        lines.append(ln)
    if not done: lines.append(f"{key}={val}")
    if data: open(f + ".bak", "wb").write(data)
    open(f + ".tmp", "wb").write((b"\xef\xbb\xbf" if bom else b"") + (nl.join(lines) + nl).encode("utf-8"))
    os.replace(f + ".tmp", f)


def log_tail(n=6000):
    p = os.path.join(B, "logs", "phat-hinh.log")
    try:
        with open(p, "rb") as fh:
            fh.seek(0, 2); size = fh.tell(); fh.seek(max(0, size - 900_000))
            return fh.read().decode("utf-8", "replace").splitlines()[-n:]
    except OSError:
        return []


def session_mix(lines):
    """Đếm phiên trong nhật ký: {(đường, loại app): số} — đường = direct (thẳng) / ws (vòng Cloudflare)."""
    mix = collections.Counter()
    for ln in lines:
        m = re.search(r"▶ \S+ ← \S+ \((direct|ws), ([^)]*)\)", ln)
        if m: mix[(m.group(1), m.group(2).strip() or "?")] += 1
    return mix


def netcheck(fix=False, lan=None, pub=None, target=None):
    """In chẩn đoán đường nối thẳng. Trả: 0 = cổng mở được · 1 = chưa · 3 = (--fix) đã đổi sang cổng mới (in NEWPORT=…)."""
    print(f"== Đường nối THẲNG · máy chủ {NODE_ID} · cổng phát hình TCP {PORT}")
    lip = lan or lan_ip(); pip_ = public_ip() if pub is None else pub
    print(f"  IP LAN máy này:   {lip or '? (chưa nối mạng?)'}")
    print(f"  IP công khai:     {pip_ or '? (không hỏi được)'}")
    st = ctl = None; ext = ""; cg = ""
    if lip:
        st, ctl, ext = igd_info(lip, target)
        if st:
            print(f"  IP WAN của modem: {ext or '?'}")
            cg = _upnp_nat_warn(ext, pip_ or "")
            if cg: print("  " + cg)
            maps = igd_mappings(st, ctl)
            if maps:
                print(f"  Modem cho xem {len(maps)} cổng đang mở:")
                for m in maps[:20]:
                    print(f"    · {m.get('NewProtocol', '?')} {m.get('NewExternalPort', '?')} → {m.get('NewInternalClient', '?')}:{m.get('NewInternalPort', '?')}"
                          f"  ({(m.get('NewPortMappingDescription') or '')[:32]})")
            else:
                print("  Modem không cho xem danh sách cổng (cổng mở tay trong trang modem thường bị giấu)")
        else:
            print(f"  ✗ UPnP: {ext}"); ext = ""
    ok, msg = upnp_open(lan=lip, pub=pip_ or "", ssdp=target) if lip else (False, "không biết IP LAN")
    print(("  ✓ " if ok else "  ✗ ") + f"cổng TCP {PORT}: {msg}")
    lines = log_tail(); mix = session_mix(lines)
    if mix:
        print("  Phiên trong nhật ký gần đây: " + " · ".join(f"{'thẳng' if k[0] == 'direct' else 'vòng Cloudflare'} ({k[1]}) {v}" for k, v in sorted(mix.items())))
        apps = sum(v for k, v in mix.items() if k[1] in ("android", "pc"))
        if apps and not sum(v for k, v in mix.items() if k[0] == "direct"):
            print("  ⚠ App điện thoại / PC CHƯA phiên nào đi thẳng → đường thẳng hỏng (cổng modem / nhà mạng) → mọi khách đi vòng Cloudflare (chậm, giật)")
    if ok and not cg: return 0
    if cg:
        print("  → Nhà mạng NAT thêm 1 lớp: đổi cổng hay mở cổng đều KHÔNG giúp. Gọi tổng đài nhà mạng (FPT 1900 6600) xin \"IP công khai / tắt CGNAT\".")
        return 1
    if not st:
        print(f"  → Modem không dùng được UPnP: vào trang modem (thường http://192.168.1.1) → NAT / Port Forwarding: TCP {PORT} → {lip}:{PORT}")
        return 1
    if not fix:
        print(f"  → Chạy lại với --fix để tự chuyển sang cổng trống khác (mở bằng UPnP), hoặc vào trang modem sửa: TCP {PORT} → {lip}:{PORT}")
        return 1
    for cand in NET_PORTS:
        if cand in (PORT, WS_PORT) or not _port_free(cand): continue
        ok2, msg2 = upnp_open(port=cand, lan=lip, pub=pip_ or "", ssdp=target)
        print(("  ✓ " if ok2 else "  · ") + f"thử cổng {cand}: {msg2}")
        if ok2:
            set_conf("STREAM_PORT", str(cand))
            print(f"  ✓ ĐÃ ĐỔI cổng phát hình {PORT} → {cand} (cloudphone.conf, bản cũ cloudphone.conf.bak) — khởi động lại phát hình để dùng.")
            print(f"NEWPORT={cand}")
            return 3
    print(f"  ✗ Không mở được cổng nào bằng UPnP → vào trang modem: NAT / Port Forwarding: TCP {PORT} → {lip}:{PORT}")
    return 1


def _save_png(frame, name):
    if frame is None: return "(không có khung nào)"
    p = os.path.join(B, "logs", "captest_" + re.sub(r"[^A-Za-z0-9_.-]", "_", name) + ".png")
    try:
        os.makedirs(os.path.dirname(p), exist_ok=True)
        from PIL import Image
        Image.fromarray(frame[:, :, 2::-1].copy()).save(p)          # BGRA → RGB
        return p
    except Exception as e:
        return f"(không lưu được ảnh: {e!r})"


def captest(name, port=None):
    """THỬ LẤY HÌNH 1 máy ngay trên máy chủ — không cần app, không cần đăng nhập, không đụng phiên khách đang xem:
         python bluestream.py --captest cp_xxx [cổng adb]
       Quay cửa sổ giả lập 3 giây → in cỡ + khung/giây + lưu ảnh logs\\captest_<tên>.png. Windows không cho quay / không ra khung
       → thử lấy hình thẳng từ Android (scrcpy) 3 giây. Trả 0 = lấy được hình."""
    print(f"== Thử lấy hình máy {name}")
    ok = False
    if WIN:
        hs = [y for xs in _same_name(name) for y in xs]
        print("  cửa sổ:" if hs else "  ✗ không thấy cửa sổ nào mang tên này (máy đang tắt? sai tên?)")
        for x in hs[:6]: print("   ·", win_info(x))
    if WIN and wgc_ok() and (C.get("CAPTURE") or "").strip().lower() not in ("scrcpy", "gdi"):
        src = WindowSource(name)
        try:
            w, h = src.open(); n0, t0 = src.n, time.time()
            time.sleep(3)
            fps = (src.n - n0) / max(0.1, time.time() - t0); fr = src.latest
            dark = fr is not None and int(fr[::16, ::16, :3].max()) < 8
            print(f"  ✓ quay cửa sổ được: phần Android {w}x{h}, {fps:.0f} khung/giây")
            print(f"    ảnh: {_save_png(fr, name)} — " + ("TOÀN ĐEN (giả lập không vẽ hình?)" if dark else "có hình"))
            hw, _ = find_window(name)
            if hw: print("    cửa sổ giờ ở:", win_info(hw))
            ok = not dark
        except CaptureBlocked as e: print("  ✗ quay cửa sổ:", e)
        except Deny as d: print("  ✗ quay cửa sổ:", d.msg)
        except Exception as e: print("  ✗ quay cửa sổ lỗi:", repr(e))
        finally: src.stop()
    if ok: return 0
    port = port or (phones_json().get(name) or {}).get("port")
    if not port:
        print("  ✗ không biết cổng adb của máy này → thêm cổng: --captest TÊN CỔNG"); return 1
    serial = f"127.0.0.1:{port}"; got = []; sv = None
    print(f"== Thử lấy hình thẳng từ Android (scrcpy) {serial}")
    try:
        print("  màn hình Android: %dx%d" % ScrcpySource(serial).open())
        sv = ScrcpyVideo(serial, 1280, 30, 3000, lambda d, k, c, p: got.append(len(d)))
        w, h = sv.start(); time.sleep(3)
        print(f"  {'✓' if got else '✗'} scrcpy: {w}x{h}, {len(got)} khung trong 3 giây")
        ok = bool(got)
    except Exception as e:
        print("  ✗ scrcpy lỗi:", repr(e))
    finally:
        if sv: sv.stop()
    return 0 if ok else 1


def _png_size(path):
    try:
        b = open(path, "rb").read(24)
        return struct.unpack(">II", b[16:24]) if b[:8] == b"\x89PNG\r\n\x1a\n" else None
    except OSError: return None


def _shot(serial, path):
    """Chụp màn hình THẬT của Android (không qua bộ nén) → file PNG. True = được."""
    try:
        p = subprocess.run([ADB, "-s", serial, "exec-out", "screencap", "-p"], capture_output=True, timeout=20, creationflags=NOWIN)
        if p.returncode == 0 and p.stdout[:8] == b"\x89PNG\r\n\x1a\n": open(path, "wb").write(p.stdout); return True
    except Exception: pass
    return False


def _raw_shot(serial):
    """28/11a: chụp màn hình THẬT của Android dạng thô (RGBA, không nén PNG — nhanh) → (rộng, cao, bytes RGBA) hoặc None.
       Đầu file screencap: rộng, cao, kiểu điểm ảnh (+ hệ màu ở Android 9+) → lấy đúng w*h*4 byte CUỐI như cpapi."""
    try:
        p = subprocess.run([ADB, "-s", serial, "exec-out", "screencap"], capture_output=True, timeout=20, creationflags=NOWIN)
        raw = p.stdout or b""
        if p.returncode != 0 or len(raw) < 16: return None
        w, h = struct.unpack("<II", raw[:8]); n = w * h * 4
        if not (0 < w <= 4096 and 0 < h <= 4096) or len(raw) < n + 12: return None
        return w, h, raw[len(raw) - n:]
    except Exception:
        return None


NOISE_BAD = float(C.get("NOISE_BAD") or 0.25)     # 28/11a: độ nhiễu màn thật ≥ ngưỡng này = giả lập VẼ HỎNG (hình nền / icon / ảnh thành rác màu)
NOISE_OK = 0.12                                    # dưới ngưỡng này chắc chắn là màn bình thường (chữ, nút, ảnh, game)


def noise_score(w, h, px, step=6, bpp=4):
    """28/11a: ĐỘ NHIỄU của 1 khung hình (0–1) = tỉ lệ điểm ảnh "lởm chởm": độ sáng (kênh xanh lá) lệch hẳn khỏi trung bình 2 điểm kề
       theo chiều ngang HOẶC dọc (đạo hàm bậc 2 > 60/255). Giao diện thật (vùng phẳng + chữ / nút / ảnh) gần như luôn < 0,10 — chỉ mép chữ
       mới "lởm chởm"; màn bị giả lập vẽ hỏng (28/11 Máy 12GB: hình nền, icon, ảnh thành rác màu, chữ vẫn nét) > 0,3.
       Chỉ lấy mẫu: mỗi `step` hàng, cách 1 điểm (≈ 1/12 ảnh) → ~0,1 giây cho màn 720x1280, không cần numpy. Ảnh hỏng / quá nhỏ → None."""
    try:
        if w < 16 or h < 16 or len(px) < w * h * bpp: return None
        g = px[1::bpp] if bpp > 1 else px                  # kênh G (RGBA / RGB) — đủ thay độ sáng để đo nhiễu
        rough = tot = 0
        for y in range(4, h - 4, step):
            r0 = y * w; up = g[r0 - w: r0]; row = g[r0: r0 + w]; dn = g[r0 + w: r0 + 2 * w]
            for x in range(2, w - 2, 2):
                c2 = row[x] * 2
                tot += 1
                if abs(c2 - row[x - 1] - row[x + 1]) > 60 or abs(c2 - up[x] - dn[x]) > 60: rough += 1
        return rough / tot if tot else None
    except Exception:
        return None


def _noise_txt(v):
    if v is None: return "không đo được"
    return f"{v:.2f} → " + ("NHIỄU (vẽ hỏng)" if v >= NOISE_BAD else "bình thường" if v < NOISE_OK else "hơi lởm chởm (game / ảnh nhiều chi tiết?)")


GFX_CHECK = (C.get("GFX_CHECK") or "1").strip() != "0"   # 28/11b: tự canh màn thật bị vẽ hỏng trong phiên khách (GFX_CHECK=0: tắt)
GFX_BAD = float(C.get("GFX_BAD") or 0.30)                  # ngưỡng độ nhiễu để NHẮC khách (cao hơn NOISE_BAD cho chắc — không nhắc nhầm)
GFX_SEVERE = float(C.get("GFX_SEVERE") or 0.42)            # 02/12: nhiễu rác GPU nặng (kẻ sọc vỡ màu cả khi game đang chạy/nhấp nháy)
GFX_FIRST_S = 6.0                                          # mở máy xong chờ chừng này giây (màn kịp vẽ) rồi mới đo lần đầu
GFX_EVERY_S = float(C.get("GFX_EVERY_S") or 180)           # đo lại mỗi chừng này giây khi khách còn mở máy


def _same_frac(a, b, step=12):
    """28/11b: tỉ lệ điểm lấy mẫu (mỗi `step` điểm theo 2 chiều) gần như KHÔNG đổi giữa 2 ảnh chụp thô cùng cỡ — màn đứng yên ≈ 1."""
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


GFX_LOG = os.path.join(B, "logs", "gfx-events.log")           # 03/12a: chung với phonectl (gfx_count: máy bị lặp lại → lần bật kế đổi chế độ vẽ)


def gfx_event(name, v, where="phien"):
    """03/12a: ghi 1 lần bắt được màn vẽ hỏng (giờ · máy · độ nhiễu · lúc nào · % VRAM card đầy nhất) vào logs\\gfx-events.log. Lỗi → bỏ qua."""
    try:
        vr = ""
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"], capture_output=True, text=True,
                               timeout=15, creationflags=NOWIN)
            pc = [float(a) * 100 / float(b) for a, b in (ln.split(",")[:2] for ln in (r.stdout or "").strip().splitlines() if ln.count(",") >= 1) if float(b) > 0]
            vr = f"{max(pc):.0f}" if pc else ""
        except Exception:
            pass
        os.makedirs(os.path.dirname(GFX_LOG), exist_ok=True)
        with open(GFX_LOG, "a", encoding="utf-8") as h:
            h.write(f"{int(time.time())}\t{name}\t{(v or 0):.2f}\t{where}\t{vr}\n")
    except Exception:
        pass


def gfx_probe(serial, pause=3.0):
    """28/11b: màn THẬT đang bị giả lập VẼ HỎNG? Chụp thô 2 lần cách `pause` giây: cả 2 lần độ nhiễu ≥ GFX_BAD VÀ màn gần như đứng yên
       (rác tĩnh, như 28/11 Máy 12GB) → (True, độ nhiễu). Game đang chạy (hình hạt / nhiều chi tiết) thì màn đổi liên tục → không tính, không
       nhắc nhầm. → (False, độ nhiễu đo được hoặc None)."""
    a = _raw_shot(serial); v1 = noise_score(*a) if a else None
    if v1 is None or v1 < GFX_BAD: return False, v1
    time.sleep(pause)
    b = _raw_shot(serial); v2 = noise_score(*b) if b else None
    if v2 is None or v2 < GFX_BAD: return False, v2
    # 02/12: rác GPU nặng (v1 >= GFX_SEVERE và v2 >= GFX_SEVERE) → bắt luôn cả khi game đang chuyển động/nhấp nháy
    if v1 >= GFX_SEVERE and v2 >= GFX_SEVERE: return True, min(v1, v2)
    return _same_frac(a, b) >= 0.75, min(v1, v2)


def _ffrun(args, timeout=60):
    try:
        p = subprocess.run([FF, "-hide_banner"] + args, capture_output=True, timeout=timeout, creationflags=NOWIN)
        return p.returncode, (p.stderr or b"").decode("utf-8", "replace")
    except Exception as e: return -1, str(e)


def _frame_noise(f264, size, out_raw):
    """28/11a: giải mã khung CUỐI của file .h264 ra RGBA thô (FFmpeg) rồi đo độ nhiễu — để biết hình bộ nén phát ra có rác hay không,
       kể cả khi màn đang thay đổi (không so SSIM được)."""
    try:
        w, h = size
        if not w or not h: return None
        _ffrun(["-v", "error", "-i", f264, "-update", "1", "-f", "image2", "-c:v", "rawvideo", "-pix_fmt", "rgba", "-y", out_raw], 90)
        b = open(out_raw, "rb").read()
        n = w * h * 4
        return noise_score(w, h, b[-n:]) if len(b) >= n else None
    except Exception:
        return None


def _ssim(a, b):
    """Độ giống 2 ảnh (SSIM 0–1) bằng FFmpeg; ảnh b được co về cỡ ảnh a. Không đo được → None."""
    z = _png_size(a)
    if not z or not os.path.isfile(b): return None
    code, err = _ffrun(["-i", a, "-i", b, "-lavfi", f"[1:v]scale={z[0]}:{z[1]}:flags=area,format=yuv420p[r];[0:v]format=yuv420p[m];[m][r]ssim",
                        "-f", "null", "-"], 60)
    m = re.search(r"All:([0-9.]+)", err)
    return float(m.group(1)) if m else None


def _sps_info(au):
    """(profile, level) đọc từ SPS trong gói Annex-B."""
    for n in re.split(b"\x00\x00\x01", au or b""):
        if n and (n[0] & 0x1F) == 7 and len(n) >= 4: return n[1], n[3]
    return None


def _kh_ready(serial, wait=2.0):
    """Máy dùng được để chẩn đoán: adb nối, Android đã lên xong, đọc được cỡ màn hình. → (True, "") / (False, lý do)."""
    adb_connect(serial)
    if not adb_ready(serial, wait): return False, "adb không thấy máy (máy tắt / đang khởi động lại)"
    _, o, _ = adb(serial, "shell", "getprop sys.boot_completed", timeout=10)
    if (o or "").strip() != "1": return False, "Android chưa lên xong (đang khởi động / đang sập)"
    _devsize.pop(serial, None)
    if not device_size(serial): return False, "Android chưa trả lời (giao diện đang sập / khởi động lại)"
    return True, ""


def kiemhinh(name=None, port=None):
    """16/11k: CHẨN ĐOÁN HÌNH VỠ / NHIỄU MÀU (máy MuMu, đường scrcpy) ngay trên máy chủ — không cần app, không đụng phiên khách:
         python bluestream.py --kiemhinh TÊN_MÁY [CỔNG_ADB]
       Để máy ở MÀN HÌNH CHÍNH (đứng yên) rồi chạy. Ghi hình thẳng từ Android 4 lần, mỗi lần ~4 giây:
         A cỡ 1280 như thường · B cỡ 640 kiểu cũ (rộng 360, không chia hết 16) · C cỡ 1280 + 1 ô xem trước chạy cùng lúc · D xin 60 khung.
       Mỗi lần: khung/giây thật, số lát mỗi khung, cỡ, profile/level, số lỗi giải mã (FFmpeg), độ giống ảnh chụp màn hình thật (SSIM).
       In KẾT LUẬN; ảnh lưu ở logs\\kiemhinh_<tên>_*.png để tự xem."""
    if not name:                                             # không ghi tên → chọn máy khách đang chạy, ưu tiên FPS cao (máy đã đổi FPS)
        cand = sorted(((n, p) for n, p in phones_json().items() if str(n).startswith("cp_") and p.get("port")),
                      key=lambda x: -int(x[1].get("fps") or 30))
        for n, p in cand:
            if _kh_ready(f"127.0.0.1:{p['port']}")[0]: name, port = n, p["port"]; break
        if not name: print("  ✗ không có máy khách nào đang chạy ỔN để thử (máy tắt / chưa lên / đang sập) — chạy lại sau, hoặc ghi tên máy: --kiemhinh TÊN_MÁY"); return 1
    print(f"== Chẩn đoán hình máy {name} (bản {BS_SUB}) — để máy đứng yên ở màn hình chính trong lúc chạy (~40 giây)")
    port = port or (phones_json().get(name) or {}).get("port")
    if not port: print("  ✗ không biết cổng adb của máy này → thêm cổng: --kiemhinh TÊN CỔNG"); return 1
    serial = f"127.0.0.1:{port}"
    okr, why = _kh_ready(serial, 15)
    if not okr:
        print(f"  ✗ {why} → KHÔNG chẩn đoán được hình máy này. Máy đang sập thì chạy lệnh sửa máy trước (lệnh A / phonectl ksfix), rồi thử lại.")
        return 1
    if not ensure_jar(): print("  ✗ thiếu scrcpy-server"); return 1
    push_jar(serial)
    ld = os.path.join(B, "logs"); os.makedirs(ld, exist_ok=True)
    base = os.path.join(ld, "kiemhinh_" + re.sub(r"[^A-Za-z0-9_.-]", "_", name))
    nat = device_size(serial) or (0, 0)
    _, disp, _ = adb(serial, "shell", "dumpsys display | grep -m6 -o -E 'fps=[0-9.]+|renderFrameRate [0-9.]+'", timeout=15)
    _, ver, _ = adb(serial, "shell", "getprop ro.build.version.release", timeout=10)
    fr = sorted(set(float(x) for x in re.findall(r"(?:fps=|renderFrameRate )([0-9]+(?:\.[0-9]+)?)", disp or "")))
    print(f"  Android {ver.strip() or '?'} · màn {nat[0]}x{nat[1]} · khung/giây màn hình: {' / '.join(f'{x:g}' for x in fr) or '?'}")
    code, enc_out, _ = adb(serial, "shell", f"CLASSPATH={JAR_DEV} app_process / com.genymobile.scrcpy.Server 2.4 list_encoders=true log_level=info", timeout=25)
    encs = re.findall(r"--video-codec=h264\s+--video-encoder='?([\w.\-]+)'?", enc_out or "")
    print(f"  bộ nén H.264 trong máy: {', '.join(encs) or '?'}" + (f"  (mặc định: {encs[0]})" if encs else ""))
    try: ensure_ffmpeg()                                       # máy chủ phát hình đã tải sẵn lúc bật — thiếu thì tải 1 lần
    except Exception: pass
    ff_ok = os.path.isfile(FF) or FF == "ffmpeg"
    if not ff_ok: print("  (máy chủ chưa có FFmpeg → chỉ đếm khung, không đo lỗi giải mã / độ giống)")
    res = {}
    # 28/11a: BƯỚC 0 — MÀN HÌNH THẬT có nhiễu không (chụp thẳng trong Android, KHÔNG qua bộ nén / mạng). 28/11 Máy 12GB: bản cũ báo "SẠCH"
    # trong khi chính màn thật đã toàn rác màu (giả lập vẽ hỏng) — vì chỉ đếm lỗi giải mã. Giờ đo độ nhiễu 2 lần cách 1 giây.
    rn = []
    for _ in range(2):
        rs_ = _raw_shot(serial)
        if rs_: rn.append(noise_score(*rs_))
        time.sleep(1.0)
    rn = [x for x in rn if x is not None]
    real_noisy = bool(rn) and min(rn) >= NOISE_BAD
    print("  màn hình thật (chụp thẳng trong máy): độ nhiễu " + (" / ".join(f"{x:.2f}" for x in rn) if rn else "không đo được")
          + (" → NHIỄU: giả lập đang VẼ HỎNG hình" if real_noisy else " → bình thường" if rn and max(rn) < NOISE_OK else ""))

    def one(tag, msz, fps, kbps, with_preview=False):
        got = []; lock = threading.Lock(); sv = pv = None; out = {"tag": tag}
        def on_au(d, k, c, p):
            if d is not None:
                with lock: got.append(bytes(d))
        shot0 = base + f"_{tag}_truoc.png"; s0 = _shot(serial, shot0)
        try:
            sv = ScrcpyVideo(serial, msz, fps, kbps, on_au, iframe=1.0)
            w, h = sv.start(); out["size"] = (w, h)
            if with_preview:
                try: pv = ScrcpyVideo(serial, 480, 8, 400, lambda *a: None, iframe=1.0); pv.start()
                except Exception as e: out["pv_err"] = repr(e)[:80]
            t0 = time.time(); time.sleep(4.0); dt = max(0.5, time.time() - t0)
            out.update(frames=sv.frames_in, pk=sv.pk_in, cont=sv.cont_in, cut=getattr(sv, "cut_in", 0), fps=sv.frames_in / dt)
        except Exception as e:
            out["err"] = repr(e)[:160]
        finally:
            if pv: pv.stop()
            if sv: sv.stop()
        with lock: aus = list(got)
        if not aus: return out
        si = next((_sps_info(a) for a in aus if _sps_info(a)), None)
        if si: out["prof"] = si
        f264 = base + f"_{tag}.h264"; open(f264, "wb").write(b"".join(aus))
        shot = base + f"_{tag}_man.png"; out["shot"] = _shot(serial, shot)
        rs_ = _raw_shot(serial)                                # 28/11a: độ nhiễu màn thật ngay sau lần thử
        out["snoise"] = noise_score(*rs_) if rs_ else None
        if ff_ok:
            code, err = _ffrun(["-v", "error", "-i", f264, "-f", "null", "-"], 90)
            out["dec_err"] = len([x for x in err.splitlines() if x.strip()])
            last = base + f"_{tag}_hinh.png"
            _ffrun(["-v", "error", "-i", f264, "-update", "1", "-y", last], 90)
            st_ = _ssim(shot, shot0) if s0 and out["shot"] else None
            out["static"] = st_ is not None and st_ >= 0.9
            if out["static"] and os.path.isfile(last): out["ssim"] = _ssim(last, shot)
            rw = base + f"_{tag}_hinh.rgba"                    # 28/11a: độ nhiễu khung CUỐI bộ nén phát ra (đo được cả khi màn đang thay đổi)
            out["fnoise"] = _frame_noise(f264, out.get("size") or (0, 0), rw)
            try: os.remove(rw)
            except OSError: pass
        return out

    tests = [("A", 1280, 30, 3000, False), ("B", 640, 30, 1500, False), ("C", 1280, 30, 3000, True), ("D", 1280, 60, 3000, False)]
    for tag, msz, fps, kbps, pv in tests:
        r = one(tag, msz, fps, kbps, pv); res[tag] = r; time.sleep(1.0)
        nm = {"A": "1280 như thường", "B": "640 kiểu cũ (cỡ lẻ)", "C": "1280 + ô xem trước cùng lúc", "D": "1280 xin 60 khung"}[tag]
        if "err" in r and "frames" not in r: print(f"  {tag} {nm}: ✗ lỗi {r['err']}"); continue
        sz = r.get("size") or (0, 0); pr = r.get("prof")
        print(f"  {tag} {nm}: {sz[0]}x{sz[1]}" + ("" if sz[0] % 16 == 0 and sz[1] % 16 == 0 else " (KHÔNG chia hết 16)")
              + f" · {r.get('fps', 0):.0f} khung/giây (xin {fps}) · {r.get('pk', 0)} gói / {r.get('frames', 0)} khung"
              + (f" · {r['cont']} lát tách rời" if r.get("cont") else "") + (f" · {r['cut']} khung thiếu lát đã bỏ" if r.get("cut") else "")
              + (f" · {({66: 'Baseline', 77: 'Main', 100: 'High'}).get(pr[0], 'profile ' + str(pr[0]))} {pr[1] / 10:g}" if pr else "")
              + (f" · lỗi giải mã {r['dec_err']}" if "dec_err" in r else "")
              + (f" · giống màn thật {r['ssim']:.2f}" if r.get("ssim") is not None else " · màn đang thay đổi (không so độ giống)" if "static" in r else "")
              + (f" · nhiễu hình phát ra {r['fnoise']:.2f}" if r.get("fnoise") is not None else "")
              + (f" · nhiễu màn thật {r['snoise']:.2f}" if r.get("snoise") is not None else "")
              + (f" · ô xem trước lỗi {r['pv_err']}" if r.get("pv_err") else ""))

    def dirty(r):
        """True = hình bộ nén phát ra hỏng (mà màn thật không hỏng) · False = đã KIỂM bằng mắt máy là sạch · None = không kết luận được."""
        if not r or "frames" not in r: return None
        if r.get("dec_err", 0) > 0: return True
        fn, sn = r.get("fnoise"), r.get("snoise")
        if fn is not None and fn >= NOISE_BAD and not (sn is not None and sn >= NOISE_BAD): return True    # 28/11a: rác do bộ nén
        if r.get("ssim") is not None: return r["ssim"] < 0.6
        if fn is not None and fn < NOISE_OK: return False      # 28/11a: màn đang thay đổi nhưng khung phát ra không rác → coi là sạch
        return None
    vA, vB, vC, vD = (dirty(res.get(t)) for t in "ABCD")
    print("== KẾT LUẬN")
    said = False
    got = [t for t in "ABCD" if (res.get(t) or {}).get("frames")]
    sn_all = [x for x in [*rn, *((res.get(t) or {}).get("snoise") for t in "ABCD")] if x is not None]
    if real_noisy or (len(sn_all) >= 2 and sorted(sn_all)[len(sn_all) // 2] >= NOISE_BAD):
        print(f"  • MÀN HÌNH THẬT CỦA ANDROID ĐÃ NHIỄU (ảnh chụp thẳng trong máy, không qua bộ nén / mạng — độ nhiễu {max(sn_all):.2f}, "
              f"bình thường < {NOISE_OK:g}) → giả lập đang VẼ HỎNG hình (hình nền / icon / ảnh thành rác màu, chữ vẫn nét). KHÔNG phải lỗi "
              "đường truyền, bộ nén hay trình duyệt của khách.")
        print(f"    SỬA: tắt hẳn máy rồi bật lại — python phonectl.py restart {name}  (hoặc khách bấm “Khởi động lại máy”). "
              "28/11 Máy 12GB: nhiễu → khởi động lại → sạch, để lại 60 FPS vẫn sạch (FPS không phải nguyên nhân).")
        print(f"    Ảnh màn thật: {os.path.basename(base)}_*_man.png")
        return 0
    if not got:
        print("  ✗ KHÔNG lấy được khung hình nào ở cả 4 lần thử → máy vừa sập / mất adb giữa chừng → không kết luận được. "
              "Sửa máy trước (lệnh A / phonectl ksfix) rồi chạy lại lệnh này.")
        return 1
    miss = [t for t in "ABCD" if t not in got]
    if miss: print(f"  ⚠ lần thử {', '.join(miss)} không lấy được hình (máy chập chờn) — kết luận chỉ dựa trên {', '.join(got)}")
    if any((res.get(t) or {}).get("cont") for t in "ABCD"):
        print("  • Bộ nén trong máy chia 1 khung thành nhiều gói → bản 16/11k ĐÃ ghép lại đủ khung trước khi gửi (hết sọc / nhiễu do khung thiếu)."); said = True
    if vA is False and vB: print("  • Cỡ hình lẻ (không chia hết 16) làm hỏng hình → bản 16/11k ĐÃ luôn chọn cỡ chia hết 16."); said = True
    if vA is False and vC: print("  • 2 bộ nén chạy cùng lúc (xem trước + điều khiển) làm hỏng hình → gửi dòng này cho Claude."); said = True
    if vA is False and vD: print("  • Xin 60 khung làm hỏng hình → gửi dòng này cho Claude."); said = True
    if vA:
        print("  • Màn thật sạch nhưng hình BỘ NÉN TRONG MÁY phát ra đã rác (cả cỡ thường) → lỗi bộ nén của Android ở máy này. Xem "
              f"{os.path.basename(base)}_A_hinh.png (hình phát ra) với {os.path.basename(base)}_A_man.png (màn thật) → gửi Claude cả phần này."); said = True
    if not said and "A" not in got:
        print("  • Lần thử A (cỡ thường) không lấy được hình → chưa kết luận được, chạy lại lệnh khi máy đứng yên ở màn hình chính."); said = True
    if not said:
        seen = [t for t in got if dirty(res.get(t)) is False]  # 28/11a: chỉ nói SẠCH khi đã KIỂM hình (SSIM hoặc độ nhiễu), không chỉ đếm lỗi giải mã
        if seen and len(seen) == len(got):
            print("  • Màn thật bình thường, hình phát ra từ máy SẠCH ở mọi kiểu thử (đã đo độ nhiễu từng lần) → lỗi nằm ở đường truyền / "
                  "trình duyệt của khách (gửi Claude phần này + ảnh khách chụp).")
        else:
            print("  • CHƯA kết luận được: " + (f"chỉ kiểm được hình ở lần {', '.join(seen)}" if seen else "không đo được hình phát ra (thiếu FFmpeg?)")
                  + " — để máy đứng yên ở màn hình chính rồi chạy lại; vẫn vậy thì gửi Claude cả phần này.")
    print(f"  (file: {base}_*.h264 / *_hinh.png / *_man.png)")
    return 0


def quetnhieu(fix=False):
    """28/11a: QUÉT NHIỄU mọi máy khách đang chạy trên máy chủ này — chụp màn thật (thô, không lưu ảnh: không xem màn của khách) rồi chỉ in
       ĐỘ NHIỄU từng máy + FPS / Android / độ phân giải → biết máy nào đang bị giả lập vẽ hỏng (khách thấy rác màu) để khởi động lại, và
       nhiễu có đi theo FPS / bản Android hay không.   python bluestream.py --quetnhieu
       28/11b: máy "hỏng" = gfx_probe (2 ảnh cách 1,5 giây: nhiễu ≥ GFX_BAD VÀ đứng yên — không bắt nhầm game đang chạy).
       --sua: khởi động lại (tắt hẳn rồi bật, dữ liệu giữ nguyên) LẦN LƯỢT từng máy hỏng — admin tự chạy khi muốn sửa hết một lượt."""
    ph = {n: p for n, p in phones_json().items() if str(n).startswith("cp_") and p.get("port")}
    print(f"== Quét nhiễu màn hình {len(ph)} máy khách (bản {BS_SUB}) — chỉ đo số, KHÔNG lưu / xem ảnh màn của khách")
    rows = []
    for n, p in sorted(ph.items()):
        s = f"127.0.0.1:{p['port']}"
        adb_connect(s)
        if not adb_ready(s, 2.0): rows.append((n, p, None, False, "tắt / ngủ")); continue
        try: bad, v = gfx_probe(s, pause=1.5)
        except Exception: bad, v = False, None
        rows.append((n, p, v, bad, "" if v is not None else "không chụp được"))
    for n, p, v, bad, why in sorted(rows, key=lambda x: (not x[3], -(x[2] if x[2] is not None else -1))):
        print(f"  {'✗' if bad else '·'} {n:<18} FPS {str(p.get('fps') or 30):>3} · Android {str(p.get('android') or '?'):<3}"
              f" · {str(p.get('res') or '?'):<9} · độ nhiễu {why or _noise_txt(v)}" + (" · VẼ HỎNG (đứng yên)" if bad else ""))
    bad = [x for x in rows if x[3]]
    print(f"== {len(bad)} máy đang VẼ HỎNG" + (": " + ", ".join(x[0] for x in bad) if bad else "")
          + f" (ngưỡng {GFX_BAD:g} + màn đứng yên; đổi: GFX_BAD=… trong cloudphone.conf)")
    if not bad: return 0
    fps = sorted({str(x[1].get("fps") or 30) for x in bad}); allf = sorted({str(x[1].get("fps") or 30) for x in rows if x[2] is not None})
    print(f"  FPS của máy hỏng: {', '.join(fps)} · FPS mọi máy đo được: {', '.join(allf)}")
    if not fix:
        print("  Sửa hết một lượt (tắt hẳn rồi bật từng máy, dữ liệu giữ nguyên, app đang mở trong máy sẽ tắt): python bluestream.py --quetnhieu --sua")
        return 0
    ok = 0
    for n, p, v, _b, _w in bad:
        print(f"  ⟳ {n}: khởi động lại…", flush=True)
        try:
            r = subprocess.run([sys.executable, PHONECTL, "restart", n], cwd=B, capture_output=True, text=True, encoding="utf-8",
                               errors="replace", timeout=480, creationflags=NOWIN)
            last = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()[-1:] or [""]
            print(f"    {'✓' if r.returncode == 0 else '✗'} {last[0][:160]}"); ok += r.returncode == 0
        except Exception as e:
            print(f"    ✗ {e!r}"[:200])
    print(f"== Đã khởi động lại {ok}/{len(bad)} máy — 2–3 phút sau chạy lại --quetnhieu để kiểm")
    return 0


class _QuietNet(logging.Filter):
    """13/11d: bỏ cảnh báo của asyncio khi app ngắt ngang ("SSL connection is closed", "socket.send() raised exception.")."""
    def filter(self, rec):
        m = rec.getMessage()
        return not (m.startswith("SSL connection is closed") or m.startswith("socket.send() raised exception"))

_NET_QUIET = (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, TimeoutError)
_net_noise = [0, 0.0]
def _loop_err(loop, ctx):
    """13/11d: app / trình duyệt ngắt ngang (WinError 10054 / 10053, TLS đóng dở, máy quét cổng…) là chuyện thường → không in traceback
       đỏ đầy nhật ký phát hình (admin tưởng lỗi). Lỗi khác vẫn in như cũ. 30 phút ghi 1 dòng đếm."""
    e = ctx.get("exception"); msg = str(ctx.get("message") or "")
    noise = isinstance(e, _NET_QUIET) or (isinstance(e, OSError) and getattr(e, "winerror", None) in (64, 121, 1236, 10053, 10054, 10060)) \
        or (isinstance(e, ssl.SSLError) and msg.startswith(("SSL handshake failed", "Fatal error on SSL transport", "Error on reading from the event loop")))
    if not noise:
        try: loop.default_exception_handler(ctx)
        except Exception: pass
        return
    _net_noise[0] += 1
    if time.time() - _net_noise[1] > 1800:
        if _net_noise[1]: log(f"  (30 phút qua: {_net_noise[0]} lần app / trình duyệt ngắt ngang — bình thường, không in chi tiết)")
        _net_noise[0] = 0; _net_noise[1] = time.time()

async def main():
    logging.getLogger("asyncio").addFilter(_QuietNet())
    asyncio.get_running_loop().set_exception_handler(_loop_err)
    if not SELFTEST and (not SB or not KEY):
        log("THIẾU SUPABASE_URL / SUPABASE_SERVICE_KEY trong cloudphone.conf"); sys.exit(1)
    if WIN:
        if not emu_none(C):
            try: import numpy, windows_capture  # noqa: F401
            except ModuleNotFoundError:
                log("cài thư viện quay cửa sổ (windows-capture, numpy)…")
                subprocess.run([sys.executable, "-m", "pip", "install", "--quiet", "--disable-pip-version-check", "windows-capture", "numpy"], creationflags=NOWIN)
            except ImportError:
                pass                                         # Windows 10 trước bản 1903: không có Windows Graphics Capture → quay bằng PrintWindow
        await asyncio.to_thread(ensure_ffmpeg)
        threading.Thread(target=_boot_probe, daemon=True, name="vmode").start()   # 28/12c: thử NVENC (driver cũ → tải FFmpeg 4.4) + chọn cách lấy hình — CHẠY NỀN
        threading.Thread(target=ensure_jar, daemon=True).start()
    fp = ensure_cert()
    if not may_chinh(C): firewall()
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.load_cert_chain(CERT, CKEY)
    ctx.sni_callback = sni_pick                           # trình duyệt hỏi dN.<miền> → chứng chỉ Let's Encrypt (đường thẳng web)
    web_ctx_load()
    srv1 = await asyncio.start_server(on_direct, "0.0.0.0", PORT, ssl=ctx, limit=1 << 20)
    srv2 = await asyncio.start_server(on_ws, "127.0.0.1", WS_PORT, limit=1 << 20)
    log(f"bluestream chạy · trực tiếp TLS :{PORT} (modem mở cổng TCP {PORT} về máy này) · WebSocket 127.0.0.1:{WS_PORT} · máy chủ {NODE_ID}"
        f" · {f'giữ cú bấm {int(TAP_HOLD * 1000)} ms' if TAP_HOLD else 'chạm gửi ngay'} · {'sửa app mở nhầm màn ảo' if DISPLAY_FIX else 'TẮT sửa màn ảo'}")
    log(f"mã chứng chỉ: {fp[:16]}…  · bộ nén: {'CPU x264' if ALWAYS_CPU else f'NVENC (tối đa {NVENC_MAX}) → x264'} · ffmpeg: {FF}"
        f" · bản {BS_VER}+{BS_SUB} (ngưỡng app chậm thẳng {LAG_DROP_MS['direct']} ms / vòng {LAG_DROP_MS['ws']} ms, vòng bắt đầu {WS_START_KBPS} kbps)")
    log(f"bật hình: giữ app chờ khi bật lâu · cửa sổ quay lỗi / ra hình đen → {WGC_BAD_S / 60:g} phút sau mở máy đó lấy hình thẳng từ Android (WGC_BAD_MIN)")
    log(f"lấy hình 17/11a: {_VMODE['v'] or 'đang thử (chạy nền)'} · máy chủ LDPlayer mặc định lấy thẳng từ Android (ép quay cửa sổ: CAPTURE=wgc) · "
        "Windows đóng phiên quay cửa sổ ngay mà máy vẫn chạy → tự lấy thẳng từ Android")
    log("bản 17/11g: máy thức dậy / bật lại lâu thì báo thật cho khách · bật lỗi → tự khám máy (🩺) ghi vào nhật ký này")
    log("bản 21/11a: trạm trung chuyển máy PC cho thuê " + (f"BẬT (pcrelay {PCRELAY.PCRELAY_VER} — máy PC thuê nối vào cổng này, khách điều khiển qua web / app)"
        if PCRELAY else f"TẮT ({PCRELAY_ERR}) — phần máy điện thoại chạy như cũ"))
    log(f"bản 17/11f: KHÔNG gửi khung hình thiếu lát (chờ khung khoá kế thay vì hình vỡ) · cách chia lát phải lặp lại {SLICE_CONFIRM} khung mới tin, nhớ qua lần bật lại bộ nén · máy chủ vừa khởi động lại: khách mở máy nào máy đó lên trước")
    log(f"nén 16/11k: hình scrcpy cạnh chia hết 16 {'BẬT' if SCR_ALIGN == 16 else 'TẮT'} · ghép lát {'BẬT' if SLICE_JOIN else 'TẮT'} (chẩn đoán hình vỡ: python bluestream.py --kiemhinh TÊN_MÁY)")
    log(f"nén 16/11e: x264 {X264_PRESET} · NVENC {NVENC_PRESET} (thử khi bật bộ nén đầu tiên, lỗi → p1) · khung khoá mỗi {KEY_S:g} giây"
        + (f" · bộ đệm {VBV_S:g} giây" if VBV_S > 0 else "") + " · mạng kéo bitrate xuống thì bớt điểm ảnh / khung (mọi chất lượng)"
        " · máy Android gửi nhiều khung hơn đã xin thì tính bù · máy đang khởi động lại → báo khách chờ, tự vào khi máy lên")
    log("mở máy: " + ("màn hình Android đang tắt → tự bật sáng trước khi lấy hình (WAKE_ON_OPEN)" if WAKE_ON_OPEN else "KHÔNG tự bật sáng màn hình (WAKE_ON_OPEN=0)"))
    log("bản 12/12c: chạm vào ô nhập chữ trong máy → web / app TỰ BẬT bàn phím (" + ("BẬT — chỉ đọc khi app khách xin, 0,3 giây sau cú chạm cuối"
        if IME_WATCH else "TẮT (STREAM_IME=0)") + ")")
    log("bản 12/12j: vuốt đa nhiệm / thả tay có đà — " + (f"giãn nhịp lệnh kéo tới dồn cục (chờ tối đa {int(TOUCH_PACE * 1000)} ms)"
        if TOUCH_PACE else "TẮT giãn nhịp (TOUCH_PACE_MS=0)") + " · xoay máy không hạ xuống lệnh input · "
        + ("tắt viên \"đã dán từ bảng nhớ tạm\" (Android 12+)" if CLIPN_OFF else "giữ viên \"đã dán\" (CLIPN_OFF=0)"))
    log(f"bản 01/01r5: cloud phone tự nét lại sau mạng yếu (#162) — bộ điều nấc lớn {'BẬT' if RTC_STEP else 'TẮT (STREAM_RTC_STEP=0)'} · "
        f"đổi bộ nén không đứng hình {'BẬT' if SEAM_ON else 'TẮT (STREAM_SEAM=0)'} (chờ khung khoá ≤ {SEAM_WAIT_S:g} giây)")
    log(f"bản 12/12i: Nét 2K (cạnh dài {PRESETS['2k'][0]} · {PRESETS['2k'][2]} kbps; máy thật {max(REAL_UHD_MAXH, REAL_2K_MAXH)} · "
        f"{max(REAL_UHD_KBPS, REAL_2K_KBPS)} kbps) — web / app gửi {{q:\"hd\", uhd:2}}")
    log(f"bản 12/12h: Siêu nét cho điện thoại (cạnh dài {PRESETS['uhd'][0]} · {PRESETS['uhd'][2]} kbps; máy thật {REAL_UHD_MAXH} · {REAL_UHD_KBPS} kbps) · "
        f"Nét / Siêu nét giữ đủ điểm ảnh tới {KEEP_RES_KBPS} kbps" + (" (TẮT: STREAM_KEEP_RES_KBPS=0)" if not KEEP_RES_KBPS else ""))
    log("bản 12/12f: chữ có dấu / chữ nước ngoài vào ô trang web (Chrome, WebView, Firefox) — " + ("dán bằng Ctrl+V (trình duyệt bỏ qua phím PASTE)"
        if PASTE_CV else "TẮT (PASTE_CTRL_V=0) — vẫn phím PASTE"))
    log(f"bản 17/11e: dán vào Termux bằng Ctrl+Alt+V {'BẬT' if PASTE_TERMUX else 'TẮT (PASTE_TERMUX=0)'} · mạng yếu: mức nhớ cũ hơn "
        f"{RATE_FRESH_S / 60:g} phút → bắt đầu ≥ {RATE_FRESH_KBPS} kbps, khách tự chọn chất lượng → dò lại, yên {CEIL_CALM_S / 60:g} phút → bỏ trần cũ")
    _cbv_enc = (f"nén bằng openh264 (libcbenc md5 {CBV_LIB[1][:8]}, {CBV_THREADS} luồng)" if CBV_ENC != "omx" and len(CBV_LIB[1]) == 32
                else "nén bằng bộ nén của Android (STREAM_CBV_ENC=omx)")
    log("bản 28/11e: 📱 mở được điện thoại THẬT cắm USB (BlueReal, SQL v70) — hình + điều khiển thẳng qua adb theo số máy")
    log("bản 30/11e: chỉ vào máy nằm trên CHÍNH máy chủ này (tên máy có trong danh sách, cổng theo danh sách) — 2 máy chủ trùng NODE_ID không còn"
        " đưa khách vào nhầm máy khách khác · máy bị cloudphoned báo trùng tên thì thôi ghi địa chỉ lên web")
    log("bản 03/12a: màn bị giả lập vẽ hỏng — rác nặng (≥ %g) bắt cả khi game đang chạy · mỗi lần bắt được ghi logs\\gfx-events.log (kèm %% VRAM) để"
        " phonectl tự đổi chế độ vẽ cho máy bị lặp lại · máy PC: chủ máy + người được chia sẻ xem chung 1 luồng" % GFX_SEVERE)
    log("bản 04/12b: app chặn chụp màn (FLAG_SECURE: ngân hàng, ví, VPN, nhiều game / app chat) không còn ĐEN khi lấy hình thẳng từ Android — "
        + ("TẮT (STREAM_SECURE=0)" if not SEC_ON else
           f"Android 12 + 15: màn ảo bảo mật (scrcpy-cbsec md5 {SEC_FILE[1][:8]} chạy bằng uid 1000 qua su, hoặc daemon cpsu — MuMu 15 bật bằng "
           + ("adb root 1 lần" if SEC_ADBROOT else "adb root: TẮT (STREAM_SECURE_ADBROOT=0)") + ") · báo số máy lên web (stream.sec)"))
    log("bản 05/12b: khai đúng số khung/giây thật cho bộ nén trong máy ảo (MuMu hết vỡ hình khi chơi game) — "
        + (f"chưa đo khai {DECL_DEF}, đo lúc màn chuyển động rồi nhớ theo máy {DECL_MEM_S / 60:g} phút, lệch ×{DECL_RATIO:g} thì bật lại bộ nén"
           " (cách nhau ≥ %g giây) · máy thật / Android 9 / ô xem trước không đổi" % DECL_GAP if DECL_ON else "TẮT (STREAM_DECL_FPS=0)"))
    log("bản 05/12c: truyền âm thanh Opus về máy khách (0x1D / 0x89 / 0x8A, Android ≥ 11) — "
        + (f"BẬT ({AUDIO_BITRATE // 1000} kbps, hàng đợi ≤ {AUDIO_QMAX} gói, nghẽn bỏ tiếng trước hình) · ô xem trước / máy PC không đụng" if AUDIO_ON else "TẮT (STREAM_AUDIO=0)"))
    log("bản 05/12d: im loa máy chính tuyệt đối — "
        + (f"BẬT (quét mọi máy mỗi {SILENCE_EVERY} giây · im trước khi bật tiếng · chặn phím âm lượng vào máy · không đụng remote_submix)" if IM_LOA else "TẮT (STREAM_IM_LOA=0)"))
    if not SELFTEST and IM_LOA:
        threading.Thread(target=_silence_loop, daemon=True).start()
    if SEC_ON and not SELFTEST: ensure_sec_files(wait=False)          # tải sẵn ở luồng nền (khách mở máy đầu tiên không phải chờ)
    if STREAM_CMD and not SELFTEST: ensure_cmd_file(wait=False)       # 06/12g: bản cbsec cho lệnh K / B — cả máy chủ tắt STREAM_SECURE
    log("bản 03/12m: sổ đường nối — đếm khách / máy PC cho thuê vào trạm bằng đường nào (mạng nhà · IP công khai · VPS trung chuyển · vòng Cloudflare),"
        " ghi logs\\routes.json mỗi phút → thẻ máy chủ trên web admin. Chỉ đếm, không đổi cách phát hình")
    log("bản 30/11a: VPS trung chuyển nội địa — " + ((f"web / iPhone đi {RELAY_HOST}" + (" · app thêm đường thẳng qua VPS" if RELAY_DIRECT else ""))
                                                    if RELAY_WSS else "chưa đặt (vnrelay.py tự cài khi web có cấu hình — SQL v73)")
        + " · cloudphone.conf đổi thì tự đọc lại, không phải khởi động lại phát hình")
    log("bản 28/11f: tải tệp an toàn trên Windows cũ — thêm chứng chỉ gốc Mozilla (certifi / pip / CloudBlue PC)"
        + (f": {len(getattr(ssl, '_cb_extra', None) or [])} bộ" if WIN else " (chỉ Windows)"))
    log(f"bản 28/11b: tự phát hiện màn hình máy bị vẽ hỏng (rác màu) — " + (f"khách mở máy là đo (sau {GFX_FIRST_S:g} giây, rồi mỗi "
        f"{GFX_EVERY_S:g} giây; nhiễu ≥ {GFX_BAD:g} + đứng yên → web / app nhắc + nút Khởi động lại máy)" if GFX_CHECK else "TẮT (GFX_CHECK=0)")
        + " · admin sửa hết một lượt: python bluestream.py --quetnhieu --sua")
    log(f"bản 28/11a: ẩn thông số kỹ thuật với khách (bộ nén / cách điều khiển chỉ gửi cho admin) · chẩn đoán hình đo độ nhiễu màn thật "
        f"(--kiemhinh TÊN · --quetnhieu: mọi máy, ngưỡng {NOISE_BAD:g})")
    log("bản 27/11h: Android 9 cbvideo openh264 — " + ((f"lấy hình bằng cbvideo.jar (md5 {CBV_FILE[1][:8]}), {_cbv_enc}, đọc hình song song, "
        "xin khung khoá tức thì · "
        + ("cho MỌI máy Android 9 (web ?cbv=0 = scrcpy)" if A9_CBV_MODE == "on" else "CHỈ phiên web ?cbv=1 (chế độ thử — STREAM_A9_CBVIDEO=1 để bật cho khách)")
        + f", lỗi thì tự quay về scrcpy {CBV_BAD_S // 60} phút") if A9_CBV and len(CBV_FILE[1]) == 32 else "TẮT (STREAM_A9_CBVIDEO=0) → scrcpy như 27/11e"))
    log(f"bản 27/11e: Android 9 mượt — hình ≤ {A9_MAXH or 'theo mức'} (trừ mức Nét), khung I mỗi {SCR_IFRAME_A9:g} giây, bỏ khung → bật lại bộ nén "
        f"sau {KEY_WAIT_S_A9:g} giây, ngưỡng app chậm ×{A9_LAG_MUL:g}, hàng chờ {A9_QWAIT:g} giây (khi dùng scrcpy), không dumpsys sau cú bấm · máy MuMu không đổi")
    if A9_CBV and (C.get("EMU") or "").strip().lower() == "ld":
        threading.Thread(target=lambda: (ensure_cbv(), ensure_cbv_lib()), daemon=True).start()   # máy chủ LDPlayer: tải sẵn cbvideo.jar + libcbenc.so
    log(f"khung khoá scrcpy: Android 9 mỗi {SCR_IFRAME_A9:g} giây, chờ quá {KEY_WAIT_S_A9:g} giây thì bật lại bộ nén · máy khác mỗi "
        + (f"{SCR_KEY_S:g} giây THẬT theo khung/giây đang phát (SCRCPY_KEY_EVERY_S)" if SCR_KEY_S > 0 else f"{SCR_IFRAME:g} giây ở 60 khung/giây (kiểu cũ)")
        + (f", chờ quá {KEY_WAIT_S:g} giây thì bật lại" if KEY_WAIT_S else ""))
    log("máy tắt / Android chưa lên lúc khách mở: " + ("tự gọi bật máy đang TẮT + báo khách rõ + gợi ý nút Khởi động lại máy (BOOT_IF_OFF)" if BOOT_IF_OFF
        else "KHÔNG tự bật (BOOT_IF_OFF=0) — chỉ báo khách") + f" · mạng yếu: thấp nhất {MIN_KBPS} kbps, nhớ trần {CEIL_S / 60:g}–{CEIL_MAX_S / 60:g} phút,"
        f" khách mạng yếu thường xuyên nhớ mức {RATE_MEM_LONG_S / 3600:g} giờ")
    if not SELFTEST: threading.Thread(target=publish_loop, args=(fp,), daemon=True).start()
    if not SELFTEST and WEB_DIRECT and CF_TOKEN: threading.Thread(target=web_direct_loop, daemon=True).start()
    elif not SELFTEST: log(f"đường thẳng web: chưa bật — chạy 1 lần: python bluestream.py --webdirect (web / iPhone đang đi Cloudflare)")
    rtc_ok = RTC_ON and (not SELFTEST or os.environ.get("STREAM_RTC_TEST") == "1")   # tự kiểm: bật bằng biến môi trường
    rtc_task = asyncio.create_task(RTC_HUB.run()) if rtc_ok else None      # giữ biến: task không bị dọn
    log("bản 06/12a: đường UDP (WebRTC) cho web — " + (f"BẬT (cbrtc.exe · UDP {RTC_UDP_PORT} · hình RTP + NACK + ước lượng băng thông GCC, chạm qua DataChannel;"
        f" Tự động lên tới {RTC_AUTO_KBPS} kbps; web không thấy hình UDP thì tự về TCP)" if rtc_ok else
        ("TẮT (STREAM_RTC=0)" if not RTC_ON else "tắt khi tự kiểm")))
    log("bản 06/12b: đường UDP mượt mạng kém — cbrtc rải gói đều (pacing, kênh đệm 6 khung, đầy thì bỏ + xin khung khoá), web tự chỉnh bộ đệm chống giật 0..60 ms (06/12k; mạng giật mạnh 100 · màn đứng yên không tính là đứng hình)")
    log("bản 06/12g: lệnh tại chỗ cho bộ nén — " + ("BẬT: xin khung khoá / đổi bitrate không bật lại scrcpy (máy lấy hình thẳng từ Android)" if STREAM_CMD else "TẮT (STREAM_CMD=0)"))
    log("bản 06/12e: đường UDP qua VPS trung chuyển — " + (("BẬT: máy chủ không mở được cổng UDP vẫn đi UDP (khách → VPS → frp → cbrtc), nối thẳng được thì vẫn đi thẳng"
        if RELAY_UDP else "chờ vnrelay mở đường n<N>-udp (cần VPS trung chuyển; tắt riêng: VPS_UDP=0)") if rtc_ok else "không dùng (đường UDP đang tắt)"))
    seen_task = None if SELFTEST else asyncio.create_task(seen_loop())          # ghi máy nào đang có người xem (máy ngủ) — giữ biến: task không bị dọn
    if not SELFTEST and UPNP and not may_chinh(C): threading.Thread(target=upnp_loop, daemon=True).start()        # tự mở cổng TCP PORT trên modem (UPnP)
    elif not SELFTEST: log(f"UPnP: tắt ({'MAY_CHINH=1' if may_chinh(C) else 'UPNP=0'}) — không tự mở cổng trên modem")
    async with srv1, srv2:
        await asyncio.gather(srv1.serve_forever(), srv2.serve_forever())


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
    except Exception:
        pass
    if "--captest" in sys.argv:
        _a = sys.argv[sys.argv.index("--captest") + 1:]
        if not _a: print("Cách dùng: python bluestream.py --captest TÊN_MÁY [CỔNG_ADB]"); sys.exit(2)
        sys.exit(captest(_a[0], _a[1] if len(_a) > 1 else None))
    if "--quetnhieu" in sys.argv:                                # 28/11a: đo độ nhiễu màn thật của mọi máy khách (không lưu ảnh) · --sua: khởi động lại máy hỏng
        sys.exit(quetnhieu("--sua" in sys.argv))
    if "--kiemhinh" in sys.argv:                                 # 16/11k: chẩn đoán hình vỡ / nhiễu màu của 1 máy
        _a = sys.argv[sys.argv.index("--kiemhinh") + 1:]
        sys.exit(kiemhinh(_a[0] if _a else None, _a[1] if len(_a) > 1 else None))
    if "--upnp" in sys.argv:                                     # thử mở cổng trên modem bằng UPnP (không chạy máy chủ)
        sys.exit(upnp_cli())
    if "--webdirect" in sys.argv:                                # bật / kiểm đường thẳng cho web + iPhone (mã Cloudflare, chứng chỉ)
        sys.exit(cmd_webdirect())
    if "--netcheck" in sys.argv:                                 # chẩn đoán đường nối thẳng (+ --fix: tự đổi sang cổng mở được)
        sys.exit(netcheck(fix="--fix" in sys.argv))
    if WIN:
        try: ctypes.windll.kernel32.SetPriorityClass(ctypes.windll.kernel32.GetCurrentProcess(), 0x00008000)   # ABOVE_NORMAL (ffmpeg con cũng vậy)
        except Exception: pass
    asyncio.run(main())
