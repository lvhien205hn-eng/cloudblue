# -*- coding: utf-8 -*-
"""brstream.py — phần NỐI MẠNG của app PC BlueRoblox (giao thức phát hình v2, xem docs/STREAM-PROTOCOL.md).

Không dùng thư viện ngoài: socket + ssl + threading. Dùng chung cho cửa sổ xem máy (bluepc.py) và chạy thử.
    cli = StreamClient(endpoint_json, token_fn, phone_id, on_event)
    cli.start()      # luồng nền: nối (trực tiếp TLS → dự phòng WebSocket), tự nối lại
    cli.touch(0, 0, 0.5, 0.5) …  cli.close()
Sự kiện gửi về on_event(kind, data):
    "welcome" dict · "video" (flags, pts_us, annexb bytes) · "size" dict · "clip" str · "stats" dict
    "state" ("connecting"|"connected"|"reconnecting"|"kicked"|"error"|"closed", text) · "ping" ms
"""
import base64, hashlib, json, os, random, socket, ssl, struct, threading, time, urllib.parse

C_HELLO, C_TOUCH, C_KEY, C_TEXT, C_SCROLL, C_CMD, C_PING, C_QUALITY, C_KEYFRAME, C_CLIP, C_BYE, C_ACK = 0x01, 0x10, 0x11, 0x12, 0x13, 0x14, 0x15, 0x16, 0x17, 0x18, 0x19, 0x1A
C_MOUSE, C_MACRO, C_AUDIO_CTL, C_RTC = 0x1B, 0x1C, 0x1D, 0x1E   # 21/11: chuột thật · 01/12: macro VPS · 05/12c · H: 0x1D AUDIO_CTL · 06/12a: 0x1E RTC (đường UDP)
S_WELCOME, S_VIDEO, S_SIZE, S_CLIP, S_PONG, S_ERROR, S_STATS, S_MACRO, S_AUDIO_INFO, S_AUDIO, S_RTC = 0x81, 0x82, 0x83, 0x84, 0x85, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B
RTC_IN = frozenset((C_TOUCH, C_KEY, C_TEXT, C_SCROLL, C_CMD, C_CLIP))   # 06/12a: 6 loại thao tác đi DataChannel "in" (khớp máy chủ)
RTC_MAX_PAYLOAD = 60000
VERSION = "1.0.0"


class Fatal(Exception):
    def __init__(self, code, msg, extra=None): super().__init__(msg); self.code, self.msg, self.extra = code, msg, extra or {}


# ------------------------------------------------------------------ đường truyền
class Tls:
    """22/11 · TLS qua MemoryBIO — thay ssl.SSLSocket dùng chung nhiều luồng.
       App có 1 luồng ĐỌC (hình) + nhiều luồng GỬI (chuột / phím / ACK / PING) trên CÙNG 1 kết nối. ssl.SSLSocket (OpenSSL) KHÔNG chịu được
       đọc + ghi cùng lúc từ 2 luồng: trạng thái "đang chờ đọc" của SSL bị luồng ghi đè → luồng đọc báo lỗi giả (BlockingIOError / WinError 10035)
       hoặc ĐỨT GIẢ ("EOF occurred in violation of protocol" → recv trả rỗng = "Mất kết nối") dù mạng vẫn tốt. Máy PC gửi chuột liên tục
       (~120 gói/giây khi rê) nên đứt "cứ được tí lại". Ở đây: mọi thao tác trên đối tượng SSL nằm trong 1 khoá (chỉ mã hoá / giải mã trong RAM,
       rất nhanh); đọc / ghi socket thật nằm NGOÀI khoá; khoá ghi riêng giữ đúng thứ tự bản ghi TLS. Socket TCP thường thì đọc + ghi 2 luồng an toàn."""

    def __init__(self, raw, ctx, sni):
        self.raw = raw; self.inb = ssl.MemoryBIO(); self.outb = ssl.MemoryBIO()
        self.obj = ctx.wrap_bio(self.inb, self.outb, server_side=False, server_hostname=sni)
        self.sl = threading.Lock()                         # đối tượng SSL + 2 BIO
        self.wl = threading.Lock()                         # gửi ra socket theo đúng thứ tự
        while True:                                        # bắt tay (timeout của socket thật áp dụng)
            try:
                with self.sl: self.obj.do_handshake()
                self._flush(); break
            except ssl.SSLWantReadError:
                self._flush()
                x = raw.recv(65536)
                if not x: raise ssl.SSLError("máy chủ đóng kết nối khi bắt tay TLS")
                with self.sl: self.inb.write(x)

    def _flush(self):
        with self.wl:
            with self.sl: out = self.outb.read()
            if out: self.raw.sendall(out)

    def sendall(self, data):
        mv = memoryview(data)
        with self.wl:
            with self.sl:
                while mv:
                    k = self.obj.write(mv); mv = mv[k:]
                out = self.outb.read()
            if out: self.raw.sendall(out)

    def recv(self, n):
        """Như socket.recv: dữ liệu đã giải mã (≤ n byte) · b"" = máy chủ đóng thật · socket.timeout / OSError như socket thường."""
        while True:
            with self.sl:
                try: d = self.obj.read(n)
                except ssl.SSLWantReadError: d = None
                except (ssl.SSLZeroReturnError, ssl.SSLEOFError): d = b""
                pend = self.outb.pending
            if pend: self._flush()                         # TLS 1.3: phản hồi sau bắt tay (hiếm)
            if d is not None: return d
            x = self.raw.recv(262144)
            with self.sl:
                if x: self.inb.write(x)
                else: self.inb.write_eof()

    def getpeercert(self, binary_form=False): return self.obj.getpeercert(binary_form)

    def settimeout(self, t): self.raw.settimeout(t)

    def close(self):
        try: self.raw.close()
        except Exception: pass


class DirectConn:
    kind = "direct"

    def __init__(self, host, port, cert_hex, timeout):
        raw = socket.create_connection((host, port), timeout=timeout)
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try: raw.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 * 1024 * 1024)
        except OSError: pass
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        raw.settimeout(6)
        try:
            s = Tls(raw, ctx, "blueroblox")
            der = s.getpeercert(binary_form=True) or b""
        except BaseException:
            raw.close(); raise
        if not cert_hex or hashlib.sha256(der).hexdigest().lower() != cert_hex.lower():
            s.close(); raise ssl.SSLError("chứng chỉ máy chủ không khớp")
        s.settimeout(None)
        self.s = s; self.wlock = threading.Lock(); self.desc = f"{host}:{port}"

    def _rd(self, n):
        b = bytearray()
        while len(b) < n:
            x = self.s.recv(n - len(b))
            if not x: raise EOFError("mất kết nối")
            b += x
        return bytes(b)

    def recv(self):
        n = struct.unpack(">I", self._rd(4))[0]
        if n < 1 or n > 8 * 1024 * 1024: raise EOFError("khung hỏng")
        b = self._rd(n)
        return b[0], b[1:]

    def send(self, t, payload=b""):
        with self.wlock: self.s.sendall(struct.pack(">IB", 1 + len(payload), t) + payload)

    def settimeout(self, t): self.s.settimeout(t)

    def close(self):
        try: self.s.close()
        except Exception: pass


class WSConn:
    kind = "ws"

    def __init__(self, url, timeout):
        u = urllib.parse.urlparse(url)
        host = u.hostname; port = u.port or (443 if u.scheme == "wss" else 80)
        raw = socket.create_connection((host, port), timeout=timeout)
        raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        try: s = Tls(raw, ssl.create_default_context(), host) if u.scheme == "wss" else raw      # 22/11: TLS an toàn nhiều luồng (xem Tls)
        except BaseException:
            raw.close(); raise
        key = base64.b64encode(os.urandom(16)).decode()
        path = (u.path or "/") + ("?" + u.query if u.query else "")
        s.sendall((f"GET {path} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\nUser-Agent: BlueRobloxPC/{VERSION}\r\n\r\n").encode())
        head = b""
        while b"\r\n\r\n" not in head:
            x = s.recv(4096)
            if not x: raise EOFError("WebSocket bị từ chối")
            head += x
            if len(head) > 65536: raise EOFError("WebSocket trả lời lạ")
        hdr, _, rest = head.partition(b"\r\n\r\n")
        lines = hdr.decode("latin-1").split("\r\n")
        if " 101 " not in lines[0] + " ": raise EOFError("WebSocket: " + lines[0][:80])
        acc = base64.b64encode(hashlib.sha1((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode()).digest()).decode()
        if not any(l.lower().startswith("sec-websocket-accept:") and l.split(":", 1)[1].strip() == acc for l in lines[1:]):
            raise EOFError("WebSocket: sai mã chấp nhận")
        s.settimeout(None)
        self.s = s; self.buf = bytearray(rest); self.wlock = threading.Lock(); self.desc = host

    def _rd(self, n):
        while len(self.buf) < n:
            x = self.s.recv(max(65536, n - len(self.buf)))
            if not x: raise EOFError("mất kết nối")
            self.buf += x
        b = bytes(self.buf[:n]); del self.buf[:n]
        return b

    def _frame(self):
        b0, b1 = self._rd(2)
        n = b1 & 0x7F
        if n == 126: n = struct.unpack(">H", self._rd(2))[0]
        elif n == 127: n = struct.unpack(">Q", self._rd(8))[0]
        mk = self._rd(4) if b1 & 0x80 else None
        d = self._rd(n) if n else b""
        if mk: d = bytes(c ^ mk[i % 4] for i, c in enumerate(d))
        return b0 & 0x80, b0 & 0x0F, d

    def recv(self):
        frag = None; fop = 0
        while True:
            fin, op, d = self._frame()
            if op == 8: raise EOFError("máy chủ đóng kết nối")
            if op == 9: self._write(10, d); continue
            if op == 10: continue
            if op in (1, 2):
                if fin:
                    if op == 2 and d: return d[0], d[1:]
                    continue
                frag, fop = bytearray(d), op; continue
            if op == 0 and frag is not None:
                frag += d
                if fin:
                    if fop == 2 and frag: return frag[0], bytes(frag[1:])
                    frag = None

    def _write(self, op, data):
        n = len(data); mk = os.urandom(4)
        hdr = bytes([0x80 | op]) + (bytes([0x80 | n]) if n < 126 else (bytes([0x80 | 126]) + struct.pack(">H", n)) if n < 65536 else (bytes([0x80 | 127]) + struct.pack(">Q", n)))
        if n:
            iv = int.from_bytes(data, "little") ^ int.from_bytes((mk * (n // 4 + 1))[:n], "little")
            data = iv.to_bytes(n, "little")
        with self.wlock: self.s.sendall(hdr + mk + data)

    def send(self, t, payload=b""): self._write(2, bytes([t]) + payload)

    def settimeout(self, t): self.s.settimeout(t)

    def close(self):
        try:
            self.s.sendall(b"\x88\x80" + os.urandom(4)); self.s.close()
        except Exception: pass


# ------------------------------------------------------------------ máy khách
class StreamClient:
    def __init__(self, endpoint, token_fn, phone_id, on_event, q="auto", client="pc", fps=None, maxh=None, prefer=None, mode=None, kind="phone", fpsx=None, audio=False, rtc=False):
        self.ep, self.token_fn, self.phone, self.on_event = endpoint or {}, token_fn, phone_id, on_event
        self.kind = "pc" if kind == "pc" else "phone"   # 21/11: "pc" = máy PC thật (VPS GPU) — chào máy chủ bằng "pc" thay cho "phone"
        self.q, self.client, self.fps, self.maxh = q, client, fps, maxh
        self.fpsx = fpsx                                   # 21.11k: máy PC — khung hình/giây khách tự chọn (agent 21.11g)
        self.mode = mode                           # 17/11d: "preview" = ô xem trước (hình nhỏ, chỉ xem — máy chủ không đá phiên điều khiển đang mở)
        self.audio = bool(audio) and self.kind != "pc" and self.mode != "preview"   # 05/12c · H: gửi HELLO audio:1
        self.rtc = bool(rtc) and self.kind != "pc" and self.mode != "preview"       # 06/12a: gửi HELLO rtc:1 (chỉ cửa sổ điều khiển điện thoại)
        self.rtc_on = False; self.rtc_sender = None; self.rtc_link = None; self.last_vid = 0.0   # 06/12b: đang nhận UDP · gửi DC · RtcLink · giờ khung TCP
        self._in_lock = threading.Lock(); self._route = "tcp"; self._down_ptr = {}; self._down_key = {}   # 06/12b: giữ đường thao tác + ngón/phím đang giữ
        self.prefer = prefer                       # (kind, desc) lần trước nối được
        self.direct_fail_t = 0.0                   # lúc đường trực tiếp vừa hỏng trong phiên này (nối lại trong 5 phút thì đi Cloudflare luôn)
        self.conn = None; self.stop_flag = False; self.parked = False; self.thread = None  # 04/12d: parked = đậu nền 5 phút, đứt mạng là dừng hẳn không nối lại
        self.last_rx = 0.0; self.hello_t = 0.0; self.path = ""; self.fails = 0; self.auth_retry = False
        self.moves = {}; self.mlock = threading.Lock(); self.last_pts = 0; self.acked = 0

    @property
    def alive(self):
        """04/12d · Phiên đang sống (chưa đóng và còn socket kết nối)."""
        return not self.stop_flag and self.conn is not None

    # ---------- vòng nối / nối lại ----------
    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True); self.thread.start()

    def _paths(self):
        st = (self.ep or {}).get("stream") or {}
        cert = st.get("cert") or ""
        out = []
        direct = st.get("direct") or []
        if cert:
            for d in direct:
                if d.get("lan"): out.append(("direct", d["host"], int(d["port"]), 0.4))
            for d in direct:
                if not d.get("lan"): out.append(("direct", d["host"], int(d["port"]), 2.0))
        if st.get("ws"): out.append(("ws", st["ws"], 0, 8.0))
        if self.prefer:
            pk = tuple(self.prefer)
            # Cloudflare chỉ được đưa lên đầu khi đường trực tiếp VỪA hỏng trong phiên này (5 phút). Còn lại luôn thử trực tiếp
            # trước (tối đa ~2,4 giây) → modem mở cổng xong là app tự về đường nhanh (trước đây nhớ Cloudflare mãi mãi).
            if pk[0] == "direct" or time.time() - self.direct_fail_t < 300:
                out.sort(key=lambda p: 0 if (p[0], f"{p[1]}:{p[2]}" if p[0] == "direct" else p[1]) == pk else 1)
        return out, cert

    RACE_GAP = 0.5           # 05/12: nối SO LE như web (play.html RACE_GAP) — đường sau bắt đầu sau 0,5 giây, đường nào mở trước thì dùng

    def _connect(self):
        """05/12: trước đây thử LẦN LƯỢT (LAN 0,4 s → IP công khai 2 s → Cloudflare) → máy chủ không mở cổng ra ngoài thì
        lần vào nào cũng chờ 2–4 giây (web vào ngay vì nối so le). Nay: mở đường đầu, cứ 0,5 giây chưa xong thì mở thêm đường
        kế (các đường trước đều hỏng thì mở ngay) — đường nào nối xong trước thắng, các đường thua tự đóng. Chưa gửi HELLO nên
        đường thua không đá phiên nào."""
        paths, cert = self._paths()
        if not paths: raise Fatal("OFFLINE", "Máy chủ chưa mở đường phát hình (chưa cập nhật?).")
        cv = threading.Condition()
        res = {"conn": None, "kind": None, "a": None, "done": 0, "errs": [], "dfail": False}

        def dial(kind, a, port, to):
            c = err = None
            try: c = DirectConn(a, port, cert, to) if kind == "direct" else WSConn(a, to)
            except Exception as e: err = e
            with cv:
                res["done"] += 1
                won = c is not None and res["conn"] is None and not self.stop_flag
                if won: res["conn"], res["kind"], res["a"] = c, kind, a
                elif err is not None:
                    res["errs"].append(f"{kind} {a}: {err}")
                    if kind == "direct": res["dfail"] = True
                cv.notify_all()
            if c is not None and not won:
                try: c.close()
                except Exception: pass

        started = 0
        for i, (kind, a, port, to) in enumerate(paths):
            if self.stop_flag: break
            threading.Thread(target=dial, args=(kind, a, port, to), daemon=True).start(); started += 1
            if i == len(paths) - 1: break
            end = time.time() + self.RACE_GAP
            with cv:
                while res["conn"] is None and res["done"] < started and not self.stop_flag:
                    left = end - time.time()
                    if left <= 0: break
                    cv.wait(left)
                if res["conn"] is not None: break
        with cv:
            while res["conn"] is None and res["done"] < started and not self.stop_flag:
                cv.wait(0.25)
            c, kind, a = res["conn"], res["kind"], res["a"]
            if c is None: raise ConnectionError("; ".join(res["errs"])[-300:] or "không nối được")
            self.path = ("trực tiếp" if kind == "direct" else "trung chuyển")      # 28/11: không nêu nhà cung cấp đường vòng cho khách
            self.prefer = (kind, c.desc if kind == "direct" else a)
            if kind == "ws" and res["dfail"]: self.direct_fail_t = time.time()
            return c

    def _hello_payload(self):
        """06/12b: dựng nội dung JSON cho C_HELLO (tách riêng để dễ kiểm thử)."""
        hello = {"v": 2, "token": self.token_fn(), self.kind: self.phone, "client": self.client, "ver": VERSION, "q": self.q}
        if self.fps: hello["fps"] = int(self.fps)
        if self.maxh: hello["maxh"] = int(self.maxh)
        if self.fpsx: hello["fpsx"] = int(self.fpsx)
        if self.mode: hello["mode"] = str(self.mode)
        if self.audio: hello["audio"] = 1
        if self.rtc: hello["rtc"] = 1
        return hello

    def _run(self):
        backoff = [0.5, 1, 2, 4, 5]; attempt = 0
        while not self.stop_flag:
            self._emit("state", ("connecting" if attempt == 0 else "reconnecting", f"Đang kết nối{' lại' if attempt else ''}…"))
            try:
                self.conn = self._connect()
                self.conn.send(C_HELLO, json.dumps(self._hello_payload()).encode())
                self.conn.settimeout(6)
                self.last_rx = self.hello_t = time.time()      # hello_t: lúc bắt đầu chờ máy chủ cho vào (chờ lâu = máy đang được bật)
                threading.Thread(target=self._pinger, args=(self.conn,), daemon=True).start()
                threading.Thread(target=self._mover, args=(self.conn,), daemon=True).start()
                got_video = self._loop(self.conn)
                if got_video: attempt = 0
            except Fatal as f:
                if f.code == "AUTH" and not self.auth_retry and not self.parked:
                    self.auth_retry = True; self._emit("state", ("reconnecting", "Đang làm mới đăng nhập…"))
                    try: self.token_fn(force=True)
                    except Exception: pass
                    continue
                # 16/11: kèm gợi ý của máy chủ — fix = "reboot" (nên khởi động lại máy) · boot = 1 (máy đang được bật, thử lại sau vài giây)
                self._emit("state", ("kicked" if f.code == "KICKED" else "error", f.msg, f.code, f.extra))
                self.stop_flag = True; break
            except Exception as e:
                if self.stop_flag: break
                if self.parked:                        # 04/12d: đang đậu nền → đứt mạng là dừng hẳn, KHÔNG nối lại (HELLO có thể đá phiên mở nơi khác)
                    self.stop_flag = True; break
                self._emit("state", ("reconnecting", f"Mất kết nối ({str(e)[:80]}) — đang nối lại…"))
            finally:
                with self._in_lock:
                    self.rtc_on = False; self.rtc_sender = None; self.rtc_link = None
                    self._route = "tcp"; self._down_ptr.clear(); self._down_key.clear()
                with self.mlock:
                    self.moves.clear()
                self.last_vid = 0.0
                if self.conn: self.conn.close()
                self.conn = None
                self.hello_t = 0.0      # 22/11: hết phiên → hết "đang chờ máy chủ cho vào" (trước đây giữ giờ của phiên CŨ → app tưởng máy đang được bật lên)
            if self.stop_flag or self.parked: break    # 04/12d: đang đậu nền tuyệt đối không vòng lại gửi HELLO
            time.sleep(backoff[min(attempt, len(backoff) - 1)] * (0.8 + random.random() * 0.4)); attempt += 1
        self._emit("state", ("closed", "Đã đóng"))

    def _loop(self, c):
        got_video = False
        while not self.stop_flag:
            try:
                t, p = c.recv()
            except socket.timeout:
                raise ConnectionError("không nhận được dữ liệu 6 giây")
            self.last_rx = time.time()
            if t == S_VIDEO and len(p) > 9:
                if self.rtc_on: continue                                            # 06/12a: hình đang đi UDP → bỏ khung TCP (không giải mã, không gửi ACK)
                self.last_vid = self.last_rx
                flags, pts = struct.unpack(">BQ", p[:9]); self.last_pts = pts
                if flags & 1: self._ack()
                if not got_video: got_video = True; self.auth_retry = False; self._emit("state", ("connected", self.path))
                if not self.parked: self._emit("video", (flags, pts, p[9:]))     # 04/12d: đang đậu nền → bỏ hình (vẫn giữ last_pts + ACK + PING)
            elif t == S_WELCOME: self._emit("welcome", json.loads(p.decode("utf-8")))
            elif t == S_RTC: self._emit("rtc", json.loads(p.decode("utf-8") or "{}"))
            elif t == S_SIZE: self._emit("size", json.loads(p.decode("utf-8")))
            elif t == S_CLIP: self._emit("clip", p.decode("utf-8", "replace"))
            elif t == S_STATS: self._emit("stats", json.loads(p.decode("utf-8")))
            elif t == S_MACRO: self._on_macro(json.loads(p.decode("utf-8")))
            elif t == S_AUDIO_INFO: self._emit("audio_info", json.loads(p.decode("utf-8") or "{}"))
            elif t == S_AUDIO and len(p) > 8:
                if not self.parked: self._emit("audio", (struct.unpack(">Q", p[:8])[0], p[8:]))
            elif t == S_PONG and len(p) >= 8: self._emit("ping", max(0, int(time.time() * 1000) - struct.unpack(">Q", p[:8])[0]))
            elif t == S_ERROR:
                j = json.loads(p.decode("utf-8") or "{}")
                raise Fatal(j.get("code") or "INTERNAL", j.get("msg") or "Lỗi máy chủ", {k: j[k] for k in ("fix", "boot") if j.get(k)})
        return got_video

    def _pinger(self, c):
        """PING mỗi 2 giây — máy chủ thấy app im 15 giây là đóng phiên. 22/11: gửi lỗi 1 lần KHÔNG bỏ cuộc (trước đây luồng PING chết luôn →
           hình đứng vài giây là máy chủ tưởng app đã tắt, cắt kết nối). Kết nối hỏng thật thì luồng đọc tự phát hiện và nối lại."""
        while not self.stop_flag and self.conn is c:
            try: c.send(C_PING, struct.pack(">Q", int(time.time() * 1000)))
            except Exception: pass
            time.sleep(2)

    def _ack(self):
        if self.rtc_on: return
        if self.last_pts and self.last_pts != self.acked:
            self.acked = self.last_pts; self._send(C_ACK, struct.pack(">Q", self.last_pts))

    def _mover(self, c):
        """Gộp các lần kéo: mỗi ngón tối đa 1 lệnh kéo / 8 ms (chuột rê nhanh không làm nghẽn) + báo đã nhận hình (ACK) mỗi 0,1 giây."""
        n = 0
        while not self.stop_flag and self.conn is c:
            time.sleep(0.008); n += 1
            if n % 12 == 0: self._ack()
            with self.mlock:
                mv, self.moves = self.moves, {}
            for ptr, (x, y) in mv.items():
                self._send(C_TOUCH, struct.pack(">BBHH", 2, ptr, x, y))

    def _emit(self, k, d):
        cb = self.on_event
        if cb is None: return
        try: cb(k, d)
        except Exception: pass

    def _rtc_can_dc(self):
        """06/12b: chọn 'dc' khi UDP bật + DataChannel open + không có dấu hiệu UDP đứng (khung ≤ 1000 ms hoặc máy chủ báo < 3 fps)."""
        if not self.rtc_on or self.rtc_sender is None:
            return False
        lnk = self.rtc_link
        if lnk is None:
            return True
        if not getattr(lnk, "dc_open", True):
            return False
        now = time.monotonic()
        last_f = float(getattr(lnk, "last_frame_t", 0.0) or 0.0)
        if last_f > 0.0 and (now - last_f) <= 1.0:
            return True
        srv_t = float(getattr(lnk, "server_stats_t", 0.0) or 0.0)
        srv_fps = float(getattr(lnk, "server_fps", 0.0) or 0.0)
        if srv_t > 0.0 and (now - srv_t) < 4.5 and srv_fps < 3.0:
            return True
        return False

    def _update_held(self, t, p):
        """06/12b: cập nhật tập ngón (_down_ptr) và phím (_down_key) đang giữ (gọi trong _in_lock)."""
        if t == C_TOUCH and len(p) >= 6:
            act, ptr, x, y = struct.unpack_from(">BBHH", p, 0)
            if act == 0:
                self._down_ptr[ptr] = (x, y)
            elif act == 2:
                if ptr in self._down_ptr:
                    self._down_ptr[ptr] = (x, y)
            elif act in (1, 3):
                self._down_ptr.pop(ptr, None)
        elif t == C_KEY and len(p) >= 9:
            act, code, meta = struct.unpack_from(">BII", p, 0)
            if act == 0:
                self._down_key[code] = meta
            elif act == 1:
                self._down_key.pop(code, None)

    def _send_tcp(self, t, p=b""):
        c = self.conn
        if c is None: return False
        try: c.send(t, p); return True
        except Exception: return False

    def rtc_to_tcp(self):
        """06/12b: về TCP / đóng đường UDP / đỗ nền — nếu đang đi DC mà còn ngón/phím giữ thì gửi TOUCH cancel + KEY up qua TCP rồi đặt lại."""
        with self._in_lock:
            self.rtc_on = False
            self.rtc_sender = None
            self.rtc_link = None
            if self._route == "dc":
                with self.mlock:
                    mv, self.moves = self.moves, {}
                for ptr, xy in mv.items():
                    if ptr in self._down_ptr:
                        self._down_ptr[ptr] = xy
                if self._down_ptr or self._down_key:
                    for ptr, (x, y) in list(self._down_ptr.items()):
                        self._send_tcp(C_TOUCH, struct.pack(">BBHH", 3, ptr, x, y))
                    for code, meta in list(self._down_key.items()):
                        self._send_tcp(C_KEY, struct.pack(">BII", 1, code, meta))
                    self._down_ptr.clear()
                    self._down_key.clear()
            self._route = "tcp"

    def _send(self, t, p=b""):
        if p is None: p = b""
        # 06/12b: bộ định tuyến giữ đường cho 6 loại thao tác (chuột 0x1B / macro 0x1C / báo hiệu luôn đi TCP)
        if t in RTC_IN:
            with self._in_lock:
                empty = not self._down_ptr and not self._down_key
                if empty:
                    self._route = "dc" if self._rtc_can_dc() else "tcp"
                sent = False
                if self._route == "dc" and len(p) <= RTC_MAX_PAYLOAD:
                    fn = self.rtc_sender
                    if fn is not None:
                        try:
                            sent = bool(fn(t, p))
                        except Exception:
                            sent = False
                if not sent:
                    if empty and self._route == "dc" and len(p) <= RTC_MAX_PAYLOAD:
                        self._route = "tcp"
                    sent = self._send_tcp(t, p)
                self._update_held(t, p)
                return sent
        return self._send_tcp(t, p)

    # ---------- lệnh ----------
    @staticmethod
    def _u16(v): return max(0, min(65535, int(v * 65535 + 0.5)))

    def touch(self, action, pointer, nx, ny):
        x, y = self._u16(nx), self._u16(ny)
        if action == 2:
            with self.mlock: self.moves[pointer] = (x, y)
            return
        with self.mlock: self.moves.pop(pointer, None)
        self._send(C_TOUCH, struct.pack(">BBHH", action, pointer, x, y))

    def key(self, action, code, meta=0): self._send(C_KEY, struct.pack(">BII", action, code, meta))
    def mouse(self, action, button, nx, ny):
        """21/11 · chuột thật cho máy PC: action 0 rê · 1 nhấn · 2 nhả; button 0 trái · 1 phải · 2 giữa · 3 / 4 nút phụ."""
        self._send(C_MOUSE, struct.pack(">BBHH", int(action) & 0xFF, int(button) & 0xFF, self._u16(nx), self._u16(ny)))
    def press(self, code, meta=0): self.key(0, code, meta); self.key(1, code, meta)
    def text(self, s):
        if s: self._send(C_TEXT, s.encode("utf-8"))
    def scroll(self, nx, ny, h, v): self._send(C_SCROLL, struct.pack(">HHhh", self._u16(nx), self._u16(ny), int(h), int(v)))
    def cmd(self, name): self._send(C_CMD, json.dumps({"cmd": name}).encode())
    def rotate(self, to):
        """Xoay máy: "land" khoá ngang · "port" khoá dọc (máy chủ cũ hiểu như "rotate" đổi qua lại)."""
        self._send(C_CMD, json.dumps({"cmd": "rotate", "to": to}).encode())
    def quality(self, q, fps=None, kbps=None, fpsx=None):
        self.q = q; j = {"q": q}
        if fps: j["fps"] = fps
        if kbps: j["kbps"] = kbps
        if fpsx is not None: self.fpsx = int(fpsx) or None; j["fpsx"] = int(fpsx)      # 21.11k: 0 = về theo mức nét
        self._send(C_QUALITY, json.dumps(j).encode())
    def keyframe(self): self._send(C_KEYFRAME)
    def audio_ctl(self, on):
        """05/12c · H: báo máy chủ bật (True) / tắt gửi tiếng (False) cho phiên điện thoại."""
        if self.kind != "pc": self._send(C_AUDIO_CTL, bytes([1 if on else 0]))

    def rtc_send(self, obj):
        """06/12a: gửi gói báo hiệu WebRTC (C_RTC 0x1E, JSON UTF-8) luôn qua đường TCP."""
        return self._send(C_RTC, json.dumps(obj, ensure_ascii=False).encode("utf-8"))
    def _on_macro(self, j):
        if isinstance(j, dict) and j.get("_req") is not None:
            lk = getattr(self, "_m_lock", None)
            if lk:
                with lk:
                    ev = self._m_wait.get(j["_req"])
                    if ev:
                        self._m_res[j["_req"]] = j
                        ev.set()
        self._emit("macro", j)

    def macro_rpc(self, body, timeout=8.0):
        if not hasattr(self, "_m_lock"):
            self._m_lock = threading.Lock(); self._m_wait = {}; self._m_res = {}; self._m_seq = 1
        with self._m_lock:
            rid = self._m_seq; self._m_seq += 1
            ev = threading.Event(); self._m_wait[rid] = ev
        req = dict(body or {}); req["_req"] = rid
        try:
            self._send(C_MACRO, json.dumps(req, ensure_ascii=False).encode("utf-8"))
            if not ev.wait(timeout):
                return None
            with self._m_lock:
                return self._m_res.pop(rid, None)
        except Exception:
            return None
        finally:
            with self._m_lock:
                self._m_wait.pop(rid, None); self._m_res.pop(rid, None)

    def clip_set(self, text, paste=True):
        """paste: False = chỉ đặt bộ nhớ copy · True = dán ngay (máy tự chọn phím dán) · 2 = khách bấm Ctrl+Shift+V (máy bấm đúng tổ hợp đó)."""
        self._send(C_CLIP, bytes([2 if paste == 2 else 1 if paste else 0]) + text.encode("utf-8"))

    def close(self):
        self.stop_flag = True
        self.rtc_to_tcp()       # 06/12b: đóng màn hình / phiên — nhả ngón/phím giữ qua DC trước khi gửi BYE
        self._send(C_BYE)
        c = self.conn
        if c: c.close()
