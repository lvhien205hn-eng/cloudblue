# -*- coding: utf-8 -*-
"""rtclink.py — 06/12a: ĐƯỜNG UDP (WebRTC) cho app PC CloudBlue (giao thức §7 STREAM-PROTOCOL.md).

Hình đi RTP/UDP thẳng từ máy chủ (cbrtc / pion, H.264 packetization-mode=1), chạm / phím / chữ / cuộn / lệnh / dán
đi DataChannel "in" ([u8 loại][dữ liệu]). Đường TCP / WebSocket giữ nguyên cho báo hiệu, âm thanh, ping, thống kê và
làm đường dự phòng: mạng chặn UDP hoặc đứng hình khi máy chủ vẫn gửi → tự về TCP ngay, khách không bao giờ mất hình.

Thiếu thư viện aiortc → AVAILABLE = False, app chạy TCP như cũ không lỗi.
"""
import asyncio
import json
import math
import os
import threading
import time

try:
    from aiortc import (
        RTCConfiguration,
        RTCIceServer,
        RTCPeerConnection,
        RTCRtpReceiver,
        RTCSessionDescription,
    )
    from aiortc.mediastreams import MediaStreamError

    AVAILABLE = True
    IMPORT_ERROR = ""
except Exception as _imp_err:
    AVAILABLE = False
    IMPORT_ERROR = str(_imp_err)
    RTCConfiguration = RTCIceServer = RTCPeerConnection = RTCRtpReceiver = RTCSessionDescription = None
    MediaStreamError = Exception


STUN_URLS = (
    "stun:stun.l.google.com:19302",
    "stun:stun.cloudflare.com:3478",
)
BACKOFF_SECS = (15.0, 60.0, 300.0)        # thử lại sau 15 giây, 60 giây, rồi mỗi 5 phút (đặt lại khi chạy tốt > 60 giây)
SWITCH_FRAMES = 3                         # đủ 3 khung UDP giải mã được mới báo {"t":"on"} và tắt hình TCP
PRE_ON_TIMEOUT = 6.0                      # quá 6 giây sau offer mà hình TCP vẫn tới (> 2 giây sau offer) → về TCP
PRE_ON_TCP_GAP = 2.0
STALL_TIMEOUT = 2.5                       # đang dùng UDP mà 2,5 giây không có khung mới → kiểm tra đứng hình
SRV_STATS_FRESH = 4.5                     # sự kiện "stats" gần nhất < 4,5 giây có fps ≥ 3 → máy chủ vẫn đang gửi
SRV_AFTER = 1.0                           # 06/12g: máy chủ gửi khung sau khung cuối ta nhận ≥ 1 giây…
SRV_ARRIVE = 1.0                          # …và khung đó lẽ ra đã tới ≥ 1 giây → mới tính đứng hình UDP
HEALTHY_RESET_SECS = 60.0
RTC_MAX_PAYLOAD = 60000


def available():
    """Trả True nếu đã cài đủ aiortc để mở đường UDP."""
    return AVAILABLE


def rtc_flag_off(val):
    """06/12b: kiểm cờ rtc có phải tắt không (False / 0 / '0' / 'false'). Thiếu hoặc None = bật."""
    if val is None:
        return False
    if isinstance(val, bool):
        return not val
    if isinstance(val, (int, float)):
        return val == 0
    return str(val).strip().lower() in ("0", "false", "no", "off")


def disabled_reason(prefs_dict=None):
    """Lý do đường UDP bị tắt (chuỗi rỗng = đang cho phép bật)."""
    if not AVAILABLE:
        return "thiếu thư viện aiortc"
    env = str(os.environ.get("CB_RTC") or "").strip().lower()
    if env in ("0", "false", "no", "off"):
        return "tắt bằng CB_RTC=0"
    if isinstance(prefs_dict, dict):
        if rtc_flag_off(prefs_dict.get("rtc")):
            return "đã tắt trong cài đặt"
        if rtc_flag_off(prefs_dict.get("rtc_remote")):
            return "tắt từ xa (pc.json)"
    return ""


def enabled(prefs_dict=None):
    """Trả True nếu máy có aiortc và khách không tắt đường UDP."""
    return not disabled_reason(prefs_dict)


def _short_err(e):
    s = str(e).strip()
    return (s or type(e).__name__)[:120]


class RtcLink:
    """Quản lý 1 kết nối WebRTC song song với brstream.StreamClient trên 1 luồng asyncio nền riêng (daemon).

    Mọi hàm công khai (start, on_msg, note_server_stats, send_input, stop, shutdown, status_line) đều thread-safe.
    """

    def __init__(self, on_frame, on_fallback=None, on_state=None, log_fn=None, can_fn=None):
        self._on_frame = on_frame             # callable(av.VideoFrame) — đưa khung mới nhất lên cửa sổ hiển thị
        self._on_fallback = on_fallback       # callable() — báo Viewer đặt cờ cần khung khoá + xin keyframe TCP
        self._on_state = on_state             # callable() — báo Viewer vẽ lại bảng Thông số
        self._log = log_fn or (lambda *a: None)
        self._can_fn = can_fn                 # callable() -> bool — kiểm tra còn được bật UDP không

        self._loop = None
        self._thread = None
        self._loop_lock = threading.Lock()
        self._closed_forever = False

        # Trạng thái chỉ thay đổi trong vòng asyncio (trừ _srv_fps / _srv_stats_t và các cờ đọc từ luồng khác)
        self._seq = 0
        self._cli = None
        self._want = False                    # máy chủ báo WELCOME có "rtc": 1
        self._pc = None
        self._dc = None
        self._track_task = None
        self._tick_task = None

        self._on = False                      # True = đang nhận hình UDP + gửi thao tác qua DataChannel "in"
        self._t0 = 0.0
        self._off_t = 0.0
        self._off_wall = 0.0
        self._on_t = 0.0
        self._last_f = 0.0
        self._n = 0
        self._fails = 0
        self._next_t = 0.0
        self._init_err = False

        self._srv_fps = 0.0
        self._srv_stats_t = 0.0
        self._srv_la = None                  # 06/12g: "la" máy chủ báo (khung cuối đi UDP cách lúc gửi số liệu bao nhiêu giây)

        self._st_busy = False
        self._st_prev = None                  # {"t": monotonic, "lost": int, "frz": int, "n": int}
        self._pair = ""
        self._rtt = None
        self._conn_state = ""
        self._why = "" if AVAILABLE else "thiếu thư viện aiortc"
        self._dc_sent = 0
        self._on_ms = 0
        self._offer_sent = False
        self._answer_got = False

    # ------------------------------------------------------------------ thuộc tính đọc nhanh (thread-safe)
    @property
    def is_on(self):
        return self._on

    @property
    def frames(self):
        return self._n

    @property
    def dc_sent(self):
        return self._dc_sent

    @property
    def pair(self):
        return self._pair

    @property
    def rtt(self):
        return self._rtt

    @property
    def why(self):
        return self._why

    @property
    def want(self):
        return self._want

    @property
    def offer_sent(self):
        return self._offer_sent

    @property
    def answer_got(self):
        return self._answer_got

    @property
    def on_ms(self):
        return self._on_ms

    @property
    def last_frame_t(self):
        """06/12b: giờ monotonic nhận khung UDP gần nhất (0.0 nếu chưa có)."""
        return self._last_f

    @property
    def server_fps(self):
        """06/12b: fps máy chủ báo gần nhất trong S_STATS."""
        return self._srv_fps

    @property
    def server_stats_t(self):
        """06/12b: giờ monotonic nhận S_STATS gần nhất (0.0 nếu chưa có)."""
        return self._srv_stats_t

    @property
    def dc_open(self):
        """06/12b: DataChannel 'in' đang open và PeerConnection chưa hỏng/đóng."""
        dc = self._dc
        if dc is None or dc.readyState != "open":
            return False
        pc = self._pc
        if pc is not None and getattr(pc, "connectionState", "") in ("disconnected", "failed", "closed"):
            return False
        return True

    @staticmethod
    def _detach_cli(cli):
        """06/12b: báo StreamClient về TCP (gửi cancel/up qua TCP nếu đang giữ ngón/phím trên DC)."""
        if cli is None:
            return
        fn = getattr(cli, "rtc_to_tcp", None)
        if fn is not None:
            try:
                fn()
                return
            except Exception:
                pass
        cli.rtc_on = False
        cli.rtc_sender = None
        if hasattr(cli, "rtc_link"):
            cli.rtc_link = None

    # ------------------------------------------------------------------ vòng asyncio nền (1 luồng daemon)
    def _ensure_loop(self):
        with self._loop_lock:
            if self._closed_forever or not AVAILABLE:
                return None
            if self._loop is not None and not self._loop.is_closed():
                return self._loop
            ready = threading.Event()
            holder = [None]

            def runner():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                holder[0] = loop
                ready.set()
                try:
                    loop.run_forever()
                finally:
                    try:
                        pending = [t for t in asyncio.all_tasks(loop) if not t.done()]
                        for t in pending:
                            t.cancel()
                        if pending:
                            loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
                        loop.run_until_complete(loop.shutdown_asyncgens())
                    except Exception:
                        pass
                    try:
                        loop.close()
                    except Exception:
                        pass

            th = threading.Thread(target=runner, name="rtclink-loop", daemon=True)
            th.start()
            ready.wait(timeout=5.0)
            self._loop = holder[0]
            self._thread = th
            return self._loop

    def _notify_ui(self):
        cb = self._on_state
        if cb is not None:
            try:
                cb()
            except Exception:
                pass

    def _can_run(self):
        if not AVAILABLE or self._closed_forever:
            return False
        if self._can_fn is not None:
            try:
                if not self._can_fn():
                    return False
            except Exception:
                return False
        return True

    # ------------------------------------------------------------------ API công khai (thread-safe)
    def start(self, cli, want=True):
        """Gọi khi nhận S_WELCOME (want = bool(welcome.get('rtc'))) hoặc nhận lại phiên đậu nền."""
        if not AVAILABLE:
            self._want = False
            self._why = "thiếu thư viện aiortc"
            self._notify_ui()
            return
        loop = self._ensure_loop()
        if loop is None:
            return
        try:
            loop.call_soon_threadsafe(self._on_welcome_in_loop, cli, bool(want))
        except RuntimeError:
            pass

    def on_msg(self, j):
        """Nhận gói S_RTC (0x8B, dict) từ luồng đọc brstream."""
        loop = self._loop
        if loop is None or loop.is_closed() or not isinstance(j, dict):
            return
        try:
            loop.call_soon_threadsafe(self._handle_msg_in_loop, j)
        except RuntimeError:
            pass

    def _srv_sending(self, now):
        """Máy chủ còn gửi hình mà ta không nhận được? 06/12g: máy chủ báo "la" → chỉ True khi máy chủ đã gửi khung SAU khung cuối ta nhận
           ≥ SRV_AFTER giây và khung đó lẽ ra đã tới ≥ SRV_ARRIVE giây. Điện thoại thật màn đứng yên gửi khung từng đợt (S10: 0,25–2,5
           khung/giây) → "fps ≥ 3" của đợt trước làm tưởng đứng hình rồi về TCP oan. Máy chủ cũ (không có "la") → quy tắc fps ≥ 3."""
        if not (self._srv_stats_t > 0.0 and now - self._srv_stats_t < SRV_STATS_FRESH):
            return False
        la = self._srv_la
        if la is not None:
            srv_last = self._srv_stats_t - la
            return srv_last - self._last_f > SRV_AFTER and now - srv_last > SRV_ARRIVE
        return self._srv_fps >= 3.0

    def note_server_stats(self, d):
        """Cập nhật S_STATS từ máy chủ để biết máy chủ còn đang gửi hình (fps ≥ 3) hay không."""
        if not isinstance(d, dict):
            return
        try:
            self._srv_fps = float(d.get("fps") or 0.0)
        except (TypeError, ValueError):
            self._srv_fps = 0.0
        try:
            self._srv_la = float(d["la"]) if d.get("la") is not None else None
        except (TypeError, ValueError):
            self._srv_la = None
        self._srv_stats_t = time.monotonic()

    def send_input(self, msg_type, payload=b""):
        """Gửi thao tác qua DataChannel 'in' (thread-safe). Trả True nếu đã đẩy sang UDP, False để đi TCP."""
        if not self._on:
            return False
        dc = self._dc
        if dc is None or dc.readyState != "open":
            return False
        if payload is None:
            payload = b""
        if len(payload) > RTC_MAX_PAYLOAD:
            return False
        loop = self._loop
        if loop is None or loop.is_closed():
            return False
        pkt = bytes([msg_type & 0xFF]) + bytes(payload)
        try:
            loop.call_soon_threadsafe(self._dc_send_in_loop, dc, pkt)
            return True
        except RuntimeError:
            return False

    def stop(self, send_off=False, why="", clear_want=True, wait=False):
        """Đóng đường UDP (đổi máy, đỗ nền, mất mạng, tải lại). Giữ luồng asyncio để mở lại khi có WELCOME mới."""
        cli = self._cli
        self._on = False
        self._detach_cli(cli)                                 # 06/12b: về TCP + nhả ngón/phím giữ qua DC ngay
        loop = self._loop
        if loop is None or loop.is_closed():
            if clear_want:
                self._want = False
            return
        try:
            fut = asyncio.run_coroutine_threadsafe(self._stop_coro(bool(send_off), str(why or ""), bool(clear_want)), loop)
            if wait:
                fut.result(timeout=2.5)
        except Exception:
            pass

    def shutdown(self, send_off=False):
        """Đóng hẳn đường UDP + dừng luồng asyncio nền (khi đóng cửa sổ hoặc kết thúc kiểm thử)."""
        self._closed_forever = True
        cli = self._cli
        self._on = False
        self._detach_cli(cli)                                 # 06/12b: nhả ngón/phím giữ qua DC trước khi đóng cửa sổ
        loop = self._loop
        th = self._thread
        if loop is not None and not loop.is_closed():
            try:
                fut = asyncio.run_coroutine_threadsafe(self._shutdown_coro(bool(send_off)), loop)
                fut.result(timeout=2.5)
            except Exception:
                pass
            try:
                loop.call_soon_threadsafe(loop.stop)
            except Exception:
                pass
        if th is not None and th.is_alive() and th is not threading.current_thread():
            th.join(timeout=1.5)

    def status_line(self, disabled_why="", lang="vi"):
        """Dòng trạng thái ngắn cho bảng Thông số: 'Đường UDP: đang dùng (host→srflx, 12 ms)' / 'tắt — lý do'."""
        en = (lang == "en")
        if disabled_why:
            return (f"UDP path: off — {disabled_why}" if en else f"Đường UDP: tắt — {disabled_why}")
        if self._pc is not None:
            if self._on:
                parts = []
                if self._pair:
                    parts.append(self._pair)
                if self._rtt is not None:
                    parts.append(f"{self._rtt} ms")
                det = f" ({', '.join(parts)})" if parts else ""
                return (f"UDP path: active{det}" if en else f"Đường UDP: đang dùng{det}")
            return ("UDP path: connecting…" if en else "Đường UDP: đang nối…")
        if self._why:
            rem = int(math.ceil(self._next_t - time.monotonic())) if self._next_t > time.monotonic() else 0
            retry = (f" (retry in {rem}s)" if en else f" (thử lại sau {rem} giây)") if rem > 0 else ""
            return (f"UDP path: off — {self._why}{retry}" if en else f"Đường UDP: tắt — {self._why}{retry}")
        if not self._want:
            return ("UDP path: off — disabled on server" if en else "Đường UDP: tắt — máy chủ chưa bật")
        return ("UDP path: waiting…" if en else "Đường UDP: chờ nối…")

    # ------------------------------------------------------------------ xử lý bên trong vòng asyncio
    def _ensure_tick_task(self):
        if self._tick_task is None or self._tick_task.done():
            self._tick_task = asyncio.ensure_future(self._tick_loop())

    def _on_welcome_in_loop(self, cli, want):
        prev = self._cli
        if prev is not None and prev is not cli:
            self._detach_cli(prev)                            # 06/12b: chuyển sang phiên mới → nhả sạch phiên cũ
        self._cli = cli
        self._want = want
        self._fails = 0
        self._next_t = 0.0
        self._init_err = False
        self._why = ""
        self._ensure_tick_task()
        if not want:
            asyncio.ensure_future(self._close_pc_coro())
            self._notify_ui()
            return
        if self._can_run():
            asyncio.ensure_future(self._start_pc_coro())
        else:
            self._notify_ui()

    def _dc_send_in_loop(self, dc, pkt):
        if dc is not self._dc:
            return
        if dc.readyState == "open":
            try:
                dc.send(pkt)
                self._dc_sent += 1
                return
            except Exception as e:
                self._log("rtc dc send:", _short_err(e))
        # 06/12b: kênh đóng / gửi lỗi khi vẫn là phiên hiện tại → gửi bù qua TCP để không mất tin
        cli = self._cli
        if cli is not None and len(pkt) >= 1 and hasattr(cli, "_send_tcp"):
            cli._send_tcp(pkt[0], pkt[1:])

    async def _close_pc_coro(self):
        self._seq += 1
        pc = self._pc
        tt = self._track_task
        cli = self._cli
        self._pc = None
        self._dc = None
        self._track_task = None
        self._on = False
        self._n = 0
        self._off_t = 0.0
        self._off_wall = 0.0
        self._on_t = 0.0
        self._last_f = 0.0
        self._st_prev = None
        self._st_busy = False
        self._rtt = None
        self._conn_state = ""
        self._detach_cli(cli)                                 # 06/12b: đóng PC → luôn về TCP và nhả ngón/phím giữ trên DC
        if tt is not None and not tt.done():
            tt.cancel()
            try:
                await tt
            except BaseException:
                pass
        if pc is not None:
            try:
                await asyncio.wait_for(pc.close(), timeout=2.0)
            except Exception:
                pass

    async def _stop_coro(self, send_off, why, clear_want):
        cli = self._cli
        if send_off and self._pc is not None and cli is not None:
            try:
                msg = {"t": "off"}
                if why:
                    msg["why"] = why[:80]
                cli.rtc_send(msg)
            except Exception:
                pass
        if clear_want:
            self._want = False
            self._cli = None
            self._fails = 0
            self._next_t = 0.0
            self._why = ""
        await self._close_pc_coro()
        self._notify_ui()

    async def _shutdown_coro(self, send_off):
        await self._stop_coro(send_off, "đóng cửa sổ" if send_off else "", True)
        tk = self._tick_task
        self._tick_task = None
        if tk is not None and not tk.done():
            tk.cancel()
            try:
                await tk
            except BaseException:
                pass

    async def _down_coro(self, why, from_srv=False):
        was_on = self._on
        had_pc = self._pc is not None
        cli = self._cli
        self._on = False
        self._detach_cli(cli)                                 # 06/12b: về TCP → gửi cancel/up qua TCP nếu còn ngón/phím giữ trên DC
        if had_pc and not from_srv and cli is not None:
            try:
                cli.rtc_send({"t": "off", "why": str(why)[:80]})
            except Exception:
                pass
        await self._close_pc_coro()
        if was_on:
            cb = self._on_fallback
            if cb is not None:
                try:
                    cb()
                except Exception:
                    pass
            elif cli is not None:
                try:
                    cli.keyframe()
                except Exception:
                    pass
        if had_pc:
            self._fails += 1
            delay = BACKOFF_SECS[min(self._fails - 1, len(BACKOFF_SECS) - 1)]
            self._next_t = time.monotonic() + delay
        self._why = str(why)
        self._log("UDP → TCP:", self._why)
        self._notify_ui()

    async def _start_pc_coro(self):
        await self._close_pc_coro()
        cli = self._cli
        if cli is None or not getattr(cli, "alive", True) or not self._can_run():
            return
        if time.monotonic() < self._next_t:
            return

        my_seq = self._seq
        self._offer_sent = False
        self._answer_got = False

        try:
            cfg = RTCConfiguration(iceServers=[RTCIceServer(urls=u) for u in STUN_URLS])
            pc = RTCPeerConnection(configuration=cfg)
        except Exception as e:
            self._init_err = True
            self._why = "tạo kết nối UDP · " + _short_err(e)
            self._next_t = time.monotonic() + 300.0
            self._log("rtc init:", self._why)
            self._notify_ui()
            return

        self._pc = pc
        self._t0 = time.monotonic()
        self._off_t = 0.0
        self._off_wall = 0.0
        self._last_f = 0.0
        self._n = 0
        self._pair = ""
        self._rtt = None
        self._why = ""
        self._conn_state = pc.connectionState

        tr = pc.addTransceiver("video", direction="recvonly")
        try:
            caps = RTCRtpReceiver.getCapabilities("video")
            if caps and caps.codecs:
                h264_pm1 = [
                    c for c in caps.codecs
                    if c.mimeType.lower() == "video/h264"
                    and str((c.parameters or {}).get("packetization-mode", "")) == "1"
                ]
                h264_other = [
                    c for c in caps.codecs
                    if c.mimeType.lower() == "video/h264" and c not in h264_pm1
                ]
                pref = h264_pm1 + h264_other
                if pref:
                    rest = [c for c in caps.codecs if c not in pref]
                    tr.setCodecPreferences(pref + rest)
        except Exception as e:
            self._log("rtc codec pref:", _short_err(e))

        dc = pc.createDataChannel("in", ordered=True)
        self._dc = dc

        @pc.on("track")
        def _on_track(track):
            if track.kind != "video":
                return
            if my_seq != self._seq or self._pc is not pc:
                return
            self._track_task = asyncio.ensure_future(self._recv_video(track, my_seq))

        @pc.on("connectionstatechange")
        def _on_conn_state():
            if my_seq != self._seq or self._pc is not pc:
                return
            st = pc.connectionState
            self._conn_state = st
            if st == "failed":
                asyncio.ensure_future(self._down_coro("UDP không thông (failed)", from_srv=False))
            else:
                self._notify_ui()

        try:
            offer = await pc.createOffer()
            # aiortc tự gom ứng viên ICE trong setLocalDescription; giới hạn 10 giây tránh treo nếu STUN bị chặn hoàn toàn
            await asyncio.wait_for(pc.setLocalDescription(offer), timeout=10.0)
        except Exception as e:
            if my_seq == self._seq and self._pc is pc:
                await self._down_coro("tạo offer · " + _short_err(e), from_srv=False)
            return

        if my_seq != self._seq or self._pc is not pc or self._cli is not cli or not getattr(cli, "alive", True):
            return

        sdp = pc.localDescription.sdp if pc.localDescription else ""
        if not sdp:
            await self._down_coro("offer rỗng", from_srv=False)
            return

        self._off_t = time.monotonic()
        self._off_wall = time.time()
        self._offer_sent = True
        cli.rtc_send({"t": "offer", "sdp": sdp})
        self._notify_ui()

    def _handle_msg_in_loop(self, j):
        t = j.get("t")
        if not t:
            return
        if t == "down":
            if self._pc is not None:
                asyncio.ensure_future(self._down_coro("máy chủ: " + str(j.get("why") or "?"), from_srv=True))
            return
        if self._pc is None:
            return
        if t == "answer" and j.get("sdp"):
            self._answer_got = True
            asyncio.ensure_future(self._apply_answer_coro(self._pc, self._seq, str(j["sdp"])))
        elif t == "err":
            asyncio.ensure_future(self._down_coro("máy chủ: " + str(j.get("why") or "?"), from_srv=True))

    async def _apply_answer_coro(self, pc, my_seq, sdp):
        try:
            await pc.setRemoteDescription(RTCSessionDescription(sdp=sdp, type="answer"))
        except Exception as e:
            if my_seq == self._seq and self._pc is pc:
                await self._down_coro("answer · " + _short_err(e), from_srv=False)

    async def _recv_video(self, track, my_seq):
        q = getattr(track, "_queue", None)
        while my_seq == self._seq:
            try:
                frame = await track.recv()
            except (MediaStreamError, asyncio.CancelledError):
                break
            except Exception as e:
                self._log("rtc recv:", _short_err(e))
                break
            if my_seq != self._seq:
                break

            # Chỉ giữ khung MỚI NHẤT nếu hàng đợi đã tích thêm khung mới (không dồn trễ)
            cnt = 1
            if q is not None:
                while True:
                    try:
                        nxt = q.get_nowait()
                    except asyncio.QueueEmpty:
                        break
                    if nxt is None:
                        try:
                            q.put_nowait(None)
                        except Exception:
                            pass
                        break
                    frame = nxt
                    cnt += 1

            now = time.monotonic()
            self._n += cnt
            self._last_f = now

            if not self._on:
                if self._n < SWITCH_FRAMES:
                    continue
                cli = self._cli
                if cli is None or not getattr(cli, "alive", True):
                    break
                self._on = True
                self._on_t = now
                self._on_ms = max(0, int(round((now - self._t0) * 1000)))
                cli.rtc_link = self                           # 06/12b: cung cấp giờ khung UDP + fps S_STATS cho bộ định tuyến
                cli.rtc_sender = self.send_input
                cli.rtc_on = True
                cli.rtc_send({"t": "on", "ms": self._on_ms})
                self._log(f"UDP ON sau {self._on_ms} ms")
                self._notify_ui()

            if self._fails and now - self._on_t > HEALTHY_RESET_SECS:
                self._fails = 0

            cb = self._on_frame
            if cb is not None:
                try:
                    cb(frame)
                except Exception as e:
                    self._log("rtc frame:", _short_err(e))

    async def _tick_loop(self):
        """Mỗi 1 giây: canh lỗi (trước on 6 s · sau on đứng hình 2,5 s), tự thử lại sau backoff, và gửi thống kê st."""
        while not self._closed_forever:
            await asyncio.sleep(1.0)
            if self._closed_forever:
                break
            cli = self._cli
            if self._pc is None:
                if (
                    self._want
                    and not self._init_err
                    and cli is not None
                    and getattr(cli, "alive", True)
                    and not getattr(cli, "parked", False)
                    and self._can_run()
                    and time.monotonic() >= self._next_t
                ):
                    await self._start_pc_coro()
                continue

            now = time.monotonic()
            if not self._on:
                last_vid = getattr(cli, "last_vid", 0.0) if cli is not None else 0.0
                if self._off_t and now - self._off_t > PRE_ON_TIMEOUT and last_vid > self._off_wall + PRE_ON_TCP_GAP:
                    secs = int(round(now - self._off_t))
                    await self._down_coro(f"không có hình UDP sau {secs} giây (mạng chặn UDP?)", from_srv=False)
                    continue
            else:
                if self._last_f and now - self._last_f > STALL_TIMEOUT:
                    sending = self._srv_sending(now)
                    cs = self._pc.connectionState if self._pc is not None else ""
                    if sending or cs in ("disconnected", "failed"):
                        await self._down_coro(f"đứng hình UDP {now - self._last_f:.1f} giây", from_srv=False)
                        continue

            await self._collect_stats_coro()

    async def _collect_stats_coro(self):
        pc = self._pc
        if pc is None or self._st_busy:
            return
        self._st_busy = True
        try:
            rep = await pc.getStats()
            if pc is not self._pc:
                return
            inb = None
            sel_id = ""
            pairs = []
            for x in rep.values():
                tp = getattr(x, "type", "")
                if tp == "inbound-rtp" and getattr(x, "kind", "") == "video":
                    inb = x
                elif tp == "transport" and getattr(x, "selectedCandidatePairId", None):
                    sel_id = x.selectedCandidatePairId
                elif tp == "candidate-pair":
                    pairs.append(x)

            pr = rep.get(sel_id) if sel_id else None
            if pr is None:
                for x in pairs:
                    st_str = str(getattr(x, "state", "")).lower()
                    if getattr(x, "nominated", False) and (st_str == "succeeded" or st_str.endswith(".succeeded")):
                        pr = x
                        break
            if pr is not None:
                lc = rep.get(getattr(pr, "localCandidateId", ""))
                rc = rep.get(getattr(pr, "remoteCandidateId", ""))
                lct = getattr(lc, "candidateType", None) or "?"
                rct = getattr(rc, "candidateType", None) or "?"
                self._pair = f"{lct}→{rct}"
                rtt_s = getattr(pr, "currentRoundTripTime", None)
                if rtt_s is not None:
                    self._rtt = max(0, int(round(float(rtt_s) * 1000.0)))

            if not self._on:
                return

            now = time.monotonic()
            cur_lost = int(getattr(inb, "packetsLost", 0) or 0) if inb is not None else 0
            cur_frz = int(getattr(inb, "freezeCount", 0) or 0) if inb is not None else 0
            cur_jb = int(round(float(getattr(inb, "jitter", 0.0) or 0.0) * 1000.0)) if inb is not None else 0
            cur_n = self._n

            prev = self._st_prev
            self._st_prev = {"t": now, "lost": cur_lost, "frz": cur_frz, "n": cur_n}
            if prev is None:
                self._notify_ui()
                return

            dt = max(0.05, now - prev["t"])
            fps = round(max(0, cur_n - prev["n"]) / dt, 1)
            d_lost = max(0, cur_lost - prev["lost"])
            d_frz = max(0, cur_frz - prev["frz"])
            cli = self._cli
            if cli is not None and self._on:
                cli.rtc_send({
                    "t": "st",
                    "fps": fps,
                    "frz": d_frz,
                    "lost": d_lost,
                    "jb": cur_jb,
                    "rtt": self._rtt if self._rtt is not None else 0,
                    "pair": self._pair,
                })
            self._notify_ui()
        except Exception:
            pass
        finally:
            self._st_busy = False
