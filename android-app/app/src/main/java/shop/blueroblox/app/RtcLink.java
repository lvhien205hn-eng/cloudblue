package shop.blueroblox.app;

import android.content.Context;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;

import org.json.JSONObject;
import org.webrtc.DataChannel;
import org.webrtc.DefaultVideoDecoderFactory;
import org.webrtc.EglBase;
import org.webrtc.IceCandidate;
import org.webrtc.MediaConstraints;
import org.webrtc.MediaStream;
import org.webrtc.MediaStreamTrack;
import org.webrtc.PeerConnection;
import org.webrtc.PeerConnectionFactory;
import org.webrtc.RTCStats;
import org.webrtc.RTCStatsReport;
import org.webrtc.RendererCommon;
import org.webrtc.RtpCapabilities;
import org.webrtc.RtpReceiver;
import org.webrtc.RtpTransceiver;
import org.webrtc.SdpObserver;
import org.webrtc.SessionDescription;
import org.webrtc.SurfaceViewRenderer;
import org.webrtc.VideoFrame;
import org.webrtc.VideoSink;
import org.webrtc.VideoTrack;
import org.webrtc.audio.AudioDeviceModule;
import org.webrtc.audio.JavaAudioDeviceModule;

import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * 06/12a · ĐƯỜNG UDP (WebRTC) cho màn điều khiển 1 máy (ControlActivity):
 *  - Hình H.264 đi RTP/UDP thẳng từ cbrtc trên máy chủ (mất gói chỉ xin lại đúng gói đó, không nghẽn dây chuyền như TCP).
 *  - Thao tác chạm / phím / chữ / cuộn / lệnh / dán (0x10 0x11 0x12 0x13 0x14 0x18, ≤ 60000 byte) đi DataChannel "in".
 *  - Đường TCP / WebSocket hiện tại GIỮ NGUYÊN (báo hiệu, tiếng Opus, ping, clipboard, thống kê) và là đường dự phòng:
 *    chỉ chuyển sang UDP sau khi giải mã đủ 3 khung UDP; UDP lỗi / mạng chặn UDP / đứng hình 2,5 giây → tự về TCP ngay.
 *  - Mọi thao tác WebRTC chạy trên luồng nền dùng chung "BRS-rtc" (không chặn giao diện, không gọi dispose trên luồng tín hiệu).
 *  - Tắt thủ công: SharedPreferences("control") khoá "cb_rtc" = false (mặc định true).
 */
final class RtcLink implements StreamClient.RtcBridge {
    private static final String TAG = "BRS-rtc";
    static final String PREF_FILE = "control";
    static final String PREF_KEY = "cb_rtc";

    private static final int MAX_DC_PAYLOAD = 60_000;
    private static final long ICE_GATHER_WAIT_MS = 1_200L;
    private static final long OFFER_TIMEOUT_MS = 6_000L;
    private static final long OFFER_TCP_GRACE_MS = 2_000L;
    private static final long STALL_TIMEOUT_MS = 2_500L;
    private static final long STATS_FRESH_MS = 4_500L;
    private static final long FOREGROUND_GRACE_MS = 3_000L;
    private static final long HEALTHY_RESET_MS = 60_000L;
    private static final long TICK_MS = 1_000L;
    private static final long[] RETRY_BACKOFF_MS = {15_000L, 60_000L, 300_000L};

    // ---- dùng chung toàn tiến trình (khởi tạo lười trên luồng nền "BRS-rtc") ----
    private static final Object FACTORY_LOCK = new Object();
    private static volatile boolean factoryTried = false;
    private static volatile boolean factoryOk = false;
    private static volatile String initErr = "";
    private static EglBase sharedEgl;
    @SuppressWarnings("FieldCanBeLocal")
    private static AudioDeviceModule sharedAdm;
    private static PeerConnectionFactory sharedFactory;
    private static HandlerThread workerThread;
    private static Handler workerHandler;

    private static Handler worker() {
        synchronized (FACTORY_LOCK) {
            if (workerHandler == null) {
                workerThread = new HandlerThread("BRS-rtc");
                workerThread.setDaemon(true);
                workerThread.start();
                workerHandler = new Handler(workerThread.getLooper());
            }
            return workerHandler;
        }
    }

    /** Tuỳ chọn bật/tắt đường UDP trong SharedPreferences("control"), khoá "cb_rtc" (mặc định bật). */
    static boolean isEnabled(Context c) {
        if (c == null) return true;
        try {
            return c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).getBoolean(PREF_KEY, true);
        } catch (Throwable ignored) {
            return true;
        }
    }

    static void setEnabled(Context c, boolean on) {
        if (c == null) return;
        try {
            c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).edit().putBoolean(PREF_KEY, on).apply();
        } catch (Throwable ignored) { }
    }

    /** True nếu thư viện WebRTC chưa bị đánh dấu hỏng trên máy này. */
    static boolean isSupported() {
        return !factoryTried || factoryOk;
    }

    /** Khởi tạo trước thư viện WebRTC ở luồng nền (không chặn UI) để WELCOME về là mở được ngay. */
    static void warmup(Context c) {
        if (c == null || factoryTried || !isEnabled(c)) return;
        final Context app = c.getApplicationContext();
        worker().post(() -> ensureFactory(app));
    }

    /** Khởi tạo lười PeerConnectionFactory + EglBase dùng chung. Bắt Throwable để máy thiếu .so / x86 lạ tự về TCP. */
    private static boolean ensureFactory(Context app) {
        if (factoryTried) return factoryOk;
        synchronized (FACTORY_LOCK) {
            if (factoryTried) return factoryOk;
            factoryTried = true;
            EglBase egl = null;
            AudioDeviceModule adm = null;
            try {
                PeerConnectionFactory.initialize(
                        PeerConnectionFactory.InitializationOptions.builder(app)
                                .setEnableInternalTracer(false)
                                .createInitializationOptions());
                egl = EglBase.create();
                // Chỉ nhận hình (không nén, không thu âm) — tắt VolumeLogger cho gọn
                adm = JavaAudioDeviceModule.builder(app)
                        .setEnableVolumeLogger(false)
                        .createAudioDeviceModule();
                PeerConnectionFactory f = PeerConnectionFactory.builder()
                        .setAudioDeviceModule(adm)
                        .setVideoDecoderFactory(new DefaultVideoDecoderFactory(egl.getEglBaseContext()))
                        .createPeerConnectionFactory();
                sharedEgl = egl;
                sharedAdm = adm;
                sharedFactory = f;
                factoryOk = true;
                initErr = "";
                Log.i(TAG, "06/12a: đã nạp WebRTC (DefaultVideoDecoderFactory)");
            } catch (Throwable t) {
                factoryOk = false;
                initErr = shortErr(t);
                Log.w(TAG, "06/12a: không nạp được WebRTC, chạy TCP như cũ: " + initErr);
                if (adm != null) { try { adm.release(); } catch (Throwable ignored) { } }
                if (egl != null) { try { egl.release(); } catch (Throwable ignored) { } }
            }
            return factoryOk;
        }
    }

    // ---- trạng thái từng màn điều khiển (ControlActivity) ----
    private final Context app;
    private final StreamView view;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final Handler rtcH = worker();

    private volatile StreamClient client;
    private volatile boolean released = false;
    private volatile boolean foreground = true;
    private volatile long resumedAt = SystemClock.uptimeMillis();

    // Đọc từ nhiều luồng (BRS-net, BRS-tx, UI, decoder)
    private volatile boolean on = false;
    private volatile int seq = 0;
    private volatile boolean hasPc = false;
    private volatile boolean offerSent = false;
    private volatile boolean serverWants = false;
    private volatile long frameCount = 0L;
    private volatile long lastFrameAt = 0L;
    private volatile long onAt = 0L;
    private volatile long nextRetryAt = 0L;
    private volatile int fails = 0;
    private volatile String pair = "";
    private volatile int rttMs = -1;
    private volatile String lastWhy = "";
    private volatile String pcState = "";

    // Chỉ dùng trên luồng BRS-rtc (trừ dc bảo vệ bằng dcLock để BRS-tx gửi an toàn)
    private PeerConnection pc;
    private final Object dcLock = new Object();
    private DataChannel dc;
    private VideoTrack videoTrack;
    private VideoSink frameSink;
    private boolean waitingIce = false;
    private Runnable iceTimeoutTask;
    private long startAt = 0L;
    private long offerAt = 0L;
    private boolean statsBusy = false;
    private boolean havePrevStats = false;
    private long prevBytes = 0L, prevFrz = 0L, prevLost = 0L, prevJbn = 0L;
    private double prevJbd = 0.0;
    private boolean tickRunning = false;
    private final Runnable tickTask = this::tick;

    // Mặt vẽ WebRTC (tạo lười khi UDP thật sự bật, chỉ thao tác vòng đời trên luồng giao diện)
    private volatile SurfaceViewRenderer renderer;

    RtcLink(Context c, StreamView screen) {
        this.app = c.getApplicationContext();
        this.view = screen;
    }

    /** Gắn vào phiên StreamClient mới (hoặc phiên nhận lại từ StreamPool). Gọi trên luồng giao diện. */
    void attach(StreamClient c) {
        if (released) return;
        StreamClient old = client;
        if (old == c) return;
        if (old != null) old.setRtcBridge(null);
        client = c;
        if (c != null) c.setRtcBridge(this);
        seq++;
        boolean wasOn = on;
        on = false;
        if (wasOn) exitRtcUiAsync();
        rtcH.post(() -> {
            serverWants = false;
            lastWhy = "";
            fails = 0;
            nextRetryAt = 0L;
            stopTick();
            closePcInternal();
        });
    }

    /** Tách khỏi StreamClient hiện tại (đỗ nền / rời máy / dừng). sendOff = true khi giữ kết nối TCP (đỗ nền StreamPool). */
    void detach(boolean sendOff, String why) {
        StreamClient old = client;
        boolean had = hasPc || on;
        if (sendOff && had && old != null && old.isLive()) {
            sendOffMsg(old, why);
        }
        if (old != null) old.setRtcBridge(null);
        client = null;
        seq++;
        boolean wasOn = on;
        on = false;
        if (wasOn) exitRtcUiAsync();
        rtcH.post(() -> {
            serverWants = false;
            stopTick();
            closePcInternal();
        });
    }

    /** Cập nhật trạng thái foreground (onResume / onPause) để bỏ qua 3 giây đầu sau khi quay lại app. */
    void onForeground(boolean fg) {
        foreground = fg;
        if (fg) resumedAt = SystemClock.uptimeMillis();
    }

    /** Máy chủ vừa gửi S_WELCOME (hoặc phát lại khi nhận phiên đậu) → có "rtc":1 thì mở đường UDP song song. */
    void onWelcome(StreamClient c, JSONObject welcome) {
        if (released || c == null || welcome == null) return;
        final boolean want = truthy(welcome.opt("rtc"));
        rtcH.post(() -> {
            if (released || client != c) return;
            serverWants = want;
            if (!want) {
                lastWhy = "";
                stopTick();
                boolean wasOn = on;
                closePcInternal();
                if (wasOn) exitRtcUiAsync();
                return;
            }
            ensureTick();
            if (canStartInternal()) startInternal();
        });
    }

    /** Dọn sạch toàn bộ (gọi ở ControlActivity.onDestroy). */
    void release() {
        if (released) return;
        released = true;
        detach(false, "");
        main.post(() -> {
            SurfaceViewRenderer r = renderer;
            renderer = null;
            view.setRtcActive(false);
            view.setRtcOverlay(null);
            if (r != null) {
                try { r.release(); } catch (Throwable ignored) { }
            }
        });
    }

    // ================================================================ StreamClient.RtcBridge

    @Override public boolean isRtcOn() {
        return on && !released;
    }

    /** Gửi thao tác chạm / phím / chữ / cuộn / lệnh / dán qua DataChannel "in" (định dạng [u8 loại][dữ liệu], ≤ 60000 byte). */
    @Override public boolean sendRtcInput(int type, byte[] payload) {
        if (!on || released) return false;
        int plen = payload == null ? 0 : payload.length;
        if (plen > MAX_DC_PAYLOAD) return false;
        synchronized (dcLock) {
            DataChannel ch = dc;
            if (!on || ch == null) return false;
            try {
                if (ch.state() != DataChannel.State.OPEN) return false;
                byte[] buf = new byte[1 + plen];
                buf[0] = (byte) type;
                if (plen > 0) System.arraycopy(payload, 0, buf, 1, plen);
                return ch.send(new DataChannel.Buffer(ByteBuffer.wrap(buf), true));
            } catch (Throwable ignored) {
                return false;
            }
        }
    }

    /** Nhận tin S_RTC (0x8B) từ máy chủ (gọi từ luồng mạng BRS-net). */
    @Override public void onRtcServerMsg(JSONObject msg) {
        if (released || msg == null) return;
        rtcH.post(() -> handleServerMsg(msg));
    }

    /** Phiên TCP vừa kết thúc / sắp nối lại → đóng sạch PeerConnection và trả màn hình về TCP. */
    @Override public void onRtcSessionEnd() {
        seq++;
        boolean wasOn = on;
        on = false;
        if (wasOn) exitRtcUiAsync();
        rtcH.post(() -> {
            serverWants = false;
            stopTick();
            closePcInternal();
        });
    }

    // ================================================================ Dòng trạng thái cho khung Thông số (admin xem)

    /** Dòng trạng thái đường UDP hiện trong khung Thông số (ControlActivity.onStats). */
    String statusLine() {
        if (!isEnabled(app)) {
            return Ui.L("Đường UDP: tắt — đã tắt trong cài đặt", "UDP path: off — disabled in settings");
        }
        if (factoryTried && !factoryOk) {
            return Ui.L("Đường UDP: tắt — thiết bị không hỗ trợ", "UDP path: off — device unsupported")
                    + (initErr.isEmpty() ? "" : " (" + initErr + ")");
        }
        if (hasPc) {
            if (on) {
                StringBuilder sb = new StringBuilder();
                sb.append(Ui.L("Đường UDP: đang dùng (", "UDP path: active ("));
                sb.append(frameCount).append(Ui.L(" khung", " frames"));
                if (!pair.isEmpty()) sb.append(" · ").append(pair);
                if (rttMs >= 0) sb.append(" · ").append(rttMs).append(" ms");
                sb.append(')');
                return sb.toString();
            }
            if (offerSent) {
                return Ui.L("Đường UDP: đang nối…", "UDP path: connecting…")
                        + (pcState.isEmpty() ? "" : " · " + pcState);
            }
            return Ui.L("Đường UDP: đang chuẩn bị…", "UDP path: preparing…");
        }
        if (!lastWhy.isEmpty()) {
            long rem = nextRetryAt - SystemClock.uptimeMillis();
            String retry = rem > 0
                    ? Ui.L(" · thử lại sau " + ((rem + 999L) / 1000L) + " giây",
                            " · retry in " + ((rem + 999L) / 1000L) + " s")
                    : "";
            return Ui.L("Đường UDP: tắt — ", "UDP path: off — ") + lastWhy + retry;
        }
        if (!serverWants) {
            return Ui.L("Đường UDP: tắt — máy chủ chưa bật", "UDP path: off — server disabled");
        }
        return Ui.L("Đường UDP: đang chờ…", "UDP path: waiting…");
    }

    // ================================================================ Lõi WebRTC (chạy hoàn toàn trên luồng BRS-rtc)

    private boolean canStartInternal() {
        if (released || !serverWants || !foreground) return false;
        if (!isEnabled(app) || !isSupported()) return false;
        StreamClient c = client;
        if (c == null || !c.isLive()) return false;
        return SystemClock.uptimeMillis() >= nextRetryAt;
    }

    private void startInternal() {
        closePcInternal();
        if (!canStartInternal()) return;
        if (!ensureFactory(app) || sharedFactory == null || sharedEgl == null) {
            lastWhy = Ui.L("thiết bị không hỗ trợ WebRTC", "WebRTC unsupported") + (initErr.isEmpty() ? "" : " · " + initErr);
            return;
        }
        final int my = seq;
        final StreamClient c = client;
        if (c == null || !c.isLive()) return;

        PeerConnection newPc;
        try {
            List<PeerConnection.IceServer> ice = Arrays.asList(
                    PeerConnection.IceServer.builder("stun:stun.l.google.com:19302").createIceServer(),
                    PeerConnection.IceServer.builder("stun:stun.cloudflare.com:3478").createIceServer()
            );
            PeerConnection.RTCConfiguration cfg = new PeerConnection.RTCConfiguration(ice);
            cfg.sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN;
            cfg.bundlePolicy = PeerConnection.BundlePolicy.MAXBUNDLE;
            cfg.rtcpMuxPolicy = PeerConnection.RtcpMuxPolicy.REQUIRE;
            cfg.continualGatheringPolicy = PeerConnection.ContinualGatheringPolicy.GATHER_ONCE;
            cfg.tcpCandidatePolicy = PeerConnection.TcpCandidatePolicy.DISABLED;

            newPc = sharedFactory.createPeerConnection(cfg, new PcObserver(my));
            if (newPc == null) {
                lastWhy = Ui.L("không tạo được kết nối UDP", "failed to create PeerConnection");
                nextRetryAt = SystemClock.uptimeMillis() + RETRY_BACKOFF_MS[2];
                return;
            }
        } catch (Throwable t) {
            lastWhy = Ui.L("tạo kết nối UDP · ", "create UDP · ") + shortErr(t);
            nextRetryAt = SystemClock.uptimeMillis() + RETRY_BACKOFF_MS[2];
            Log.w(TAG, "06/12a: lỗi tạo PeerConnection", t);
            return;
        }

        pc = newPc;
        hasPc = true;
        offerSent = false;
        startAt = SystemClock.uptimeMillis();
        offerAt = 0L;
        onAt = 0L;
        lastFrameAt = 0L;
        frameCount = 0L;
        pair = "";
        rttMs = -1;
        lastWhy = "";
        pcState = "new";
        havePrevStats = false;
        statsBusy = false;

        try {
            RtpTransceiver tr = newPc.addTransceiver(
                    MediaStreamTrack.MediaType.MEDIA_TYPE_VIDEO,
                    new RtpTransceiver.RtpTransceiverInit(RtpTransceiver.RtpTransceiverDirection.RECV_ONLY));
            preferH264Packetization1(tr);

            DataChannel.Init dcInit = new DataChannel.Init();
            dcInit.ordered = true;
            DataChannel newDc = newPc.createDataChannel("in", dcInit);
            synchronized (dcLock) {
                dc = newDc;
            }

            newPc.createOffer(new SdpAdapter() {
                @Override public void onCreateSuccess(SessionDescription sdp) {
                    rtcH.post(() -> {
                        if (my != seq || pc != newPc || released) return;
                        newPc.setLocalDescription(new SdpAdapter() {
                            @Override public void onSetSuccess() {
                                rtcH.post(() -> onLocalDescSet(my, newPc));
                            }
                            @Override public void onSetFailure(String err) {
                                rtcH.post(() -> {
                                    if (my == seq) downInternal("setLocal · " + safeStr(err), false);
                                });
                            }
                        }, sdp);
                    });
                }
                @Override public void onCreateFailure(String err) {
                    rtcH.post(() -> {
                        if (my == seq) downInternal("tạo offer · " + safeStr(err), false);
                    });
                }
            }, new MediaConstraints());
        } catch (Throwable t) {
            downInternal("tạo offer · " + shortErr(t), false);
        }
    }

    /** Ưu tiên H.264 (packetization-mode=1) đứng đầu danh sách codec nhận (giữ nguyên các codec khác phía sau để tránh lỗi thương lượng). */
    private static void preferH264Packetization1(RtpTransceiver tr) {
        if (tr == null || sharedFactory == null) return;
        try {
            RtpCapabilities caps = sharedFactory.getRtpReceiverCapabilities(MediaStreamTrack.MediaType.MEDIA_TYPE_VIDEO);
            if (caps == null || caps.codecs == null || caps.codecs.isEmpty()) return;
            List<RtpCapabilities.CodecCapability> h264 = new ArrayList<>();
            List<RtpCapabilities.CodecCapability> rest = new ArrayList<>();
            for (RtpCapabilities.CodecCapability cc : caps.codecs) {
                if (cc == null) continue;
                boolean isH264 = "video/H264".equalsIgnoreCase(cc.mimeType) || "H264".equalsIgnoreCase(cc.name);
                boolean pm1 = isH264 && cc.parameters != null && "1".equals(cc.parameters.get("packetization-mode"));
                if (pm1) h264.add(cc);
                else rest.add(cc);
            }
            if (!h264.isEmpty()) {
                List<RtpCapabilities.CodecCapability> ordered = new ArrayList<>(h264.size() + rest.size());
                ordered.addAll(h264);
                ordered.addAll(rest);
                tr.setCodecPreferences(ordered);
            }
        } catch (Throwable ignored) { }
    }

    private void onLocalDescSet(int my, PeerConnection curPc) {
        if (my != seq || pc != curPc || released) return;
        if (curPc.iceGatheringState() == PeerConnection.IceGatheringState.COMPLETE) {
            sendOffer(my, curPc);
            return;
        }
        waitingIce = true;
        cancelIceTimer();
        iceTimeoutTask = () -> {
            if (my == seq && pc == curPc && waitingIce) sendOffer(my, curPc);
        };
        rtcH.postDelayed(iceTimeoutTask, ICE_GATHER_WAIT_MS);
    }

    private void sendOffer(int my, PeerConnection curPc) {
        if (my != seq || pc != curPc || released) return;
        waitingIce = false;
        cancelIceTimer();
        SessionDescription ld = curPc.getLocalDescription();
        if (ld == null || ld.description == null || ld.description.isEmpty()) {
            downInternal("không lấy được SDP offer", false);
            return;
        }
        StreamClient c = client;
        if (c == null || !c.isLive()) {
            closePcInternal();
            return;
        }
        try {
            JSONObject j = new JSONObject().put("t", "offer").put("sdp", ld.description);
            if (!c.sendRtc(j)) {
                closePcInternal();
                return;
            }
            offerAt = SystemClock.uptimeMillis();
            offerSent = true;
            Log.i(TAG, "06/12a: đã gửi offer UDP (" + ld.description.length() + " byte)");
        } catch (Throwable t) {
            downInternal("gửi offer · " + shortErr(t), false);
        }
    }

    private void handleServerMsg(JSONObject j) {
        if (released || j == null) return;
        String t = j.optString("t", "");
        if ("down".equals(t)) {
            if (pc != null) downInternal("máy chủ: " + j.optString("why", "?"), true);
            return;
        }
        if (pc == null) return;
        if ("err".equals(t)) {
            downInternal("máy chủ: " + j.optString("why", "?"), true);
            return;
        }
        if ("answer".equals(t)) {
            String sdp = j.optString("sdp", "");
            if (sdp.isEmpty()) return;
            final int my = seq;
            final PeerConnection curPc = pc;
            try {
                curPc.setRemoteDescription(new SdpAdapter() {
                    @Override public void onSetSuccess() {
                        Log.i(TAG, "06/12a: đã nhận answer UDP");
                    }
                    @Override public void onSetFailure(String err) {
                        rtcH.post(() -> {
                            if (my == seq && pc == curPc) downInternal("answer · " + safeStr(err), false);
                        });
                    }
                }, new SessionDescription(SessionDescription.Type.ANSWER, sdp));
            } catch (Throwable e) {
                downInternal("answer · " + shortErr(e), false);
            }
        }
    }

    private void attachRemoteTrack(int my, MediaStreamTrack track) {
        if (my != seq || pc == null || released) return;
        if (!(track instanceof VideoTrack)) return;
        if (videoTrack == track) return;
        if (videoTrack != null && frameSink != null) {
            try { videoTrack.removeSink(frameSink); } catch (Throwable ignored) { }
        }
        VideoTrack vt = (VideoTrack) track;
        VideoSink sink = frame -> onRtcFrame(my, frame);
        videoTrack = vt;
        frameSink = sink;
        try {
            vt.addSink(sink);
        } catch (Throwable t) {
            downInternal("gắn khung UDP · " + shortErr(t), false);
        }
    }

    /** Chạy trên luồng giải mã của WebRTC — phải nhẹ, không chặn. */
    private void onRtcFrame(int my, VideoFrame frame) {
        if (my != seq || released || frame == null) return;
        long now = SystemClock.uptimeMillis();
        long n = ++frameCount;
        lastFrameAt = now;

        if (!on) {
            // Chưa chuyển: chờ đủ 3 khung UDP giải mã thành công rồi mới báo "on" và chuyển hiển thị sang UDP
            if (n >= 3L) {
                on = true;
                onAt = now;
                final long ms = Math.max(0L, now - startAt);
                rtcH.post(() -> {
                    if (my != seq || released || !on) return;
                    StreamClient c = client;
                    if (c != null && c.isLive()) {
                        c.clearPendingAck();
                        try { c.sendRtc(new JSONObject().put("t", "on").put("ms", ms)); } catch (Throwable ignored) { }
                    }
                    Log.i(TAG, "06/12a: chuyển sang đường UDP sau " + ms + " ms");
                    enterRtcUiAsync(my);
                });
            }
            return;
        }

        StreamClient c = client;
        if (c != null) c.noteRtcFrame();
        if (fails > 0 && now - onAt > HEALTHY_RESET_MS) fails = 0;

        SurfaceViewRenderer r = renderer;
        if (r != null) {
            try { r.onFrame(frame); } catch (Throwable ignored) { }
        }
    }

    // ================================================================ Canh lỗi & báo thống kê mỗi 1 giây (luồng BRS-rtc)

    private void ensureTick() {
        if (tickRunning || released) return;
        tickRunning = true;
        rtcH.removeCallbacks(tickTask);
        rtcH.postDelayed(tickTask, TICK_MS);
    }

    private void stopTick() {
        tickRunning = false;
        rtcH.removeCallbacks(tickTask);
    }

    private void tick() {
        if (!tickRunning || released) return;
        rtcH.postDelayed(tickTask, TICK_MS);

        StreamClient c = client;
        if (c == null || !c.isLive()) return;
        long now = SystemClock.uptimeMillis();

        if (pc == null) {
            if (canStartInternal()) startInternal();
            return;
        }

        if (!on) {
            // Trước "on": hình TCP vẫn tới (> 2 s sau offer) nhưng đã > 6 s mà chưa đủ 3 khung UDP → về TCP
            if (offerAt > 0L && now - offerAt > OFFER_TIMEOUT_MS && c.lastTcpVideoAt() > offerAt + OFFER_TCP_GRACE_MS) {
                long sec = Math.round((now - offerAt) / 1000.0);
                downInternal(Ui.L("không có hình UDP sau " + sec + " giây (mạng chặn UDP?)",
                        "no UDP video after " + sec + " s (UDP blocked?)"), false);
                return;
            }
        } else if (foreground && now - resumedAt > FOREGROUND_GRACE_MS && now - lastFrameAt > STALL_TIMEOUT_MS) {
            // Sau "on": đứng hình UDP 2,5 giây khi máy chủ vẫn gửi (S_STATS < 4,5 s, fps ≥ 3) hoặc PC disconnected/failed
            JSONObject ss = c.lastServerStats();
            long ssAge = now - c.lastServerStatsAt();
            boolean sending = ss != null && ssAge >= 0L && ssAge < STATS_FRESH_MS && ss.optDouble("fps", 0.0) >= 3.0;
            PeerConnection.PeerConnectionState cs = pc.connectionState();
            PeerConnection.IceConnectionState ics = pc.iceConnectionState();
            boolean broken = cs == PeerConnection.PeerConnectionState.DISCONNECTED
                    || cs == PeerConnection.PeerConnectionState.FAILED
                    || ics == PeerConnection.IceConnectionState.DISCONNECTED
                    || ics == PeerConnection.IceConnectionState.FAILED;
            if (sending || broken) {
                String s = String.format(Locale.US, "%.1f", (now - lastFrameAt) / 1000.0);
                downInternal(Ui.L("đứng hình UDP " + s + " giây", "UDP stalled " + s + " s"), false);
                return;
            }
        }

        collectStats();
    }

    private void collectStats() {
        final PeerConnection curPc = pc;
        if (curPc == null || statsBusy) return;
        final int my = seq;
        statsBusy = true;
        try {
            curPc.getStats(report -> rtcH.post(() -> {
                statsBusy = false;
                if (my != seq || pc != curPc || released || report == null) return;
                processStats(report);
            }));
        } catch (Throwable ignored) {
            statsBusy = false;
        }
    }

    private void processStats(RTCStatsReport report) {
        Map<String, RTCStats> map = report.getStatsMap();
        if (map == null || map.isEmpty()) return;

        RTCStats inb = null;
        String selId = null;
        for (RTCStats st : map.values()) {
            if (st == null) continue;
            String type = st.getType();
            Map<String, Object> m = st.getMembers();
            if (m == null) continue;
            if ("inbound-rtp".equals(type)) {
                Object kind = m.get("kind");
                Object mt = m.get("mediaType");
                if ("video".equals(kind) || "video".equals(mt)) inb = st;
            } else if ("transport".equals(type)) {
                Object id = m.get("selectedCandidatePairId");
                if (id instanceof String && !((String) id).isEmpty()) selId = (String) id;
            }
        }

        RTCStats pr = selId != null ? map.get(selId) : null;
        if (pr == null) {
            for (RTCStats st : map.values()) {
                if (st == null || !"candidate-pair".equals(st.getType())) continue;
                Map<String, Object> m = st.getMembers();
                if (m != null && Boolean.TRUE.equals(m.get("nominated")) && "succeeded".equals(m.get("state"))) {
                    pr = st;
                    break;
                }
            }
        }

        if (pr != null && pr.getMembers() != null) {
            Map<String, Object> pm = pr.getMembers();
            String lcId = pm.get("localCandidateId") instanceof String ? (String) pm.get("localCandidateId") : null;
            String rcId = pm.get("remoteCandidateId") instanceof String ? (String) pm.get("remoteCandidateId") : null;
            String lt = candType(lcId != null ? map.get(lcId) : null);
            String rt = candType(rcId != null ? map.get(rcId) : null);
            pair = lt + "\u2192" + rt;
            Object rttObj = pm.get("currentRoundTripTime");
            if (rttObj instanceof Number) {
                double rttSec = ((Number) rttObj).doubleValue();
                if (rttSec >= 0.0 && rttSec < 60.0) rttMs = (int) Math.round(rttSec * 1000.0);
            }
        }

        if (inb == null || inb.getMembers() == null) return;
        Map<String, Object> im = inb.getMembers();
        long bytes = numLong(im.get("bytesReceived"));
        long frz = numLong(im.get("freezeCount"));
        long lost = numLong(im.get("packetsLost"));
        double jbd = numDouble(im.get("jitterBufferDelay"));
        long jbn = numLong(im.get("jitterBufferEmittedCount"));
        double fps = numDouble(im.get("framesPerSecond"));

        boolean had = havePrevStats;
        long oBytes = prevBytes, oFrz = prevFrz, oLost = prevLost, oJbn = prevJbn;
        double oJbd = prevJbd;
        havePrevStats = true;
        prevBytes = bytes;
        prevFrz = frz;
        prevLost = lost;
        prevJbn = jbn;
        prevJbd = jbd;

        if (!had || !on) return;

        StreamClient c = client;
        if (c == null || !c.isLive()) return;
        long dBytes = Math.max(0L, bytes - oBytes);
        if (dBytes > 0L) c.noteRtcBytes(dBytes);

        long dFrz = Math.max(0L, frz - oFrz);
        long dLost = Math.max(0L, lost - oLost);
        long dJn = jbn - oJbn;
        long jbMs = dJn > 0L ? Math.max(0L, Math.round(1000.0 * (jbd - oJbd) / dJn)) : 0L;

        try {
            JSONObject j = new JSONObject()
                    .put("t", "st")
                    .put("fps", Math.round(fps * 10.0) / 10.0)
                    .put("frz", dFrz)
                    .put("lost", dLost)
                    .put("jb", jbMs)
                    .put("rtt", rttMs >= 0 ? rttMs : JSONObject.NULL)
                    .put("pair", pair);
            c.sendRtc(j);
        } catch (Throwable ignored) { }
    }

    // ================================================================ Lùi về TCP & đóng sạch

    private void downInternal(String why, boolean fromServer) {
        boolean wasOn = on;
        boolean hadPc = pc != null;
        StreamClient c = client;
        if (hadPc && !fromServer && c != null && c.isLive()) {
            sendOffMsg(c, why);
        }
        closePcInternal();
        if (wasOn) {
            exitRtcUiAsync();
            if (c != null && c.isLive()) c.requestKeyframeNow();
        }
        if (hadPc) {
            fails++;
            long wait = RETRY_BACKOFF_MS[Math.min(fails - 1, RETRY_BACKOFF_MS.length - 1)];
            nextRetryAt = SystemClock.uptimeMillis() + wait;
        }
        lastWhy = why == null ? "" : why;
        Log.w(TAG, "06/12a: UDP -> TCP: " + lastWhy);
    }

    private void closePcInternal() {
        seq++;
        waitingIce = false;
        cancelIceTimer();
        on = false;
        hasPc = false;
        offerSent = false;
        frameCount = 0L;
        offerAt = 0L;
        havePrevStats = false;
        statsBusy = false;
        rttMs = -1;
        pcState = "";

        VideoTrack vt = videoTrack;
        VideoSink fs = frameSink;
        videoTrack = null;
        frameSink = null;
        if (vt != null && fs != null) {
            try { vt.removeSink(fs); } catch (Throwable ignored) { }
        }

        DataChannel oldDc;
        synchronized (dcLock) {
            oldDc = dc;
            dc = null;
        }
        if (oldDc != null) {
            try { oldDc.close(); } catch (Throwable ignored) { }
            try { oldDc.dispose(); } catch (Throwable ignored) { }
        }

        PeerConnection oldPc = pc;
        pc = null;
        if (oldPc != null) {
            try { oldPc.close(); } catch (Throwable ignored) { }
            try { oldPc.dispose(); } catch (Throwable ignored) { }
        }
    }

    private void cancelIceTimer() {
        if (iceTimeoutTask != null) {
            rtcH.removeCallbacks(iceTimeoutTask);
            iceTimeoutTask = null;
        }
    }

    private static void sendOffMsg(StreamClient c, String why) {
        try {
            String w = why == null ? "" : why;
            if (w.length() > 80) w = w.substring(0, 80);
            JSONObject j = new JSONObject().put("t", "off");
            if (!w.isEmpty()) j.put("why", w);
            c.sendRtc(j);
        } catch (Throwable ignored) { }
    }

    // ================================================================ Chuyển hiển thị (luồng giao diện)

    private void enterRtcUiAsync(final int my) {
        main.post(() -> {
            if (released || my != seq || !on) return;
            try {
                if (renderer == null) {
                    EglBase egl = sharedEgl;
                    if (egl == null) return;
                    SurfaceViewRenderer svr = new SurfaceViewRenderer(view.getContext());
                    svr.setZOrderMediaOverlay(true);
                    svr.init(egl.getEglBaseContext(), new RendererCommon.RendererEvents() {
                        @Override public void onFirstFrameRendered() {
                            main.post(() -> {
                                if (!released && on) view.notifyRtcFirstFrame();
                            });
                        }
                        @Override public void onFrameResolutionChanged(int videoWidth, int videoHeight, int rotation) {
                            final int rw = (rotation == 90 || rotation == 270) ? videoHeight : videoWidth;
                            final int rh = (rotation == 90 || rotation == 270) ? videoWidth : videoHeight;
                            if (rw > 0 && rh > 0) {
                                main.post(() -> {
                                    if (!released && on) view.setVideoSize(rw, rh);
                                });
                            }
                        }
                    });
                    svr.setScalingType(RendererCommon.ScalingType.SCALE_ASPECT_FIT);
                    svr.setEnableHardwareScaler(false);
                    svr.setMirror(false);
                    svr.setVisibility(View.GONE);
                    view.setRtcOverlay(svr);
                    renderer = svr;
                }
                view.setRtcActive(true);
                view.notifyRtcFirstFrame();
            } catch (Throwable t) {
                rtcH.post(() -> {
                    if (my == seq) downInternal("hiển thị UDP · " + shortErr(t), false);
                });
            }
        });
    }

    private void exitRtcUiAsync() {
        main.post(() -> {
            if (released) return;
            SurfaceViewRenderer r = renderer;
            if (r != null) {
                try { r.clearImage(); } catch (Throwable ignored) { }
            }
            view.setRtcActive(false);
        });
    }

    // ================================================================ Observer / tiện ích

    private final class PcObserver implements PeerConnection.Observer {
        private final int my;
        PcObserver(int my) { this.my = my; }

        @Override public void onSignalingChange(PeerConnection.SignalingState s) { }

        @Override public void onIceConnectionChange(PeerConnection.IceConnectionState s) {
            if (s == PeerConnection.IceConnectionState.FAILED) {
                rtcH.post(() -> {
                    if (my == seq && pc != null) downInternal("UDP không thông (ice failed)", false);
                });
            }
        }

        @Override public void onConnectionChange(PeerConnection.PeerConnectionState s) {
            if (s != null) pcState = s.name().toLowerCase(Locale.ROOT);
            if (s == PeerConnection.PeerConnectionState.FAILED) {
                rtcH.post(() -> {
                    if (my == seq && pc != null) downInternal("UDP không thông (failed)", false);
                });
            }
        }

        @Override public void onIceConnectionReceivingChange(boolean b) { }

        @Override public void onIceGatheringChange(PeerConnection.IceGatheringState s) {
            if (s == PeerConnection.IceGatheringState.COMPLETE) {
                rtcH.post(() -> {
                    if (my == seq && pc != null && waitingIce) sendOffer(my, pc);
                });
            }
        }

        @Override public void onIceCandidate(IceCandidate c) { }
        @Override public void onIceCandidatesRemoved(IceCandidate[] c) { }
        @Override public void onAddStream(MediaStream s) { }
        @Override public void onRemoveStream(MediaStream s) { }
        @Override public void onDataChannel(DataChannel d) { }
        @Override public void onRenegotiationNeeded() { }

        @Override public void onAddTrack(RtpReceiver receiver, MediaStream[] streams) {
            if (receiver == null) return;
            final MediaStreamTrack tr = receiver.track();
            if (tr != null) rtcH.post(() -> attachRemoteTrack(my, tr));
        }

        @Override public void onTrack(RtpTransceiver transceiver) {
            if (transceiver == null || transceiver.getReceiver() == null) return;
            final MediaStreamTrack tr = transceiver.getReceiver().track();
            if (tr != null) rtcH.post(() -> attachRemoteTrack(my, tr));
        }
    }

    private abstract static class SdpAdapter implements SdpObserver {
        @Override public void onCreateSuccess(SessionDescription sdp) { }
        @Override public void onSetSuccess() { }
        @Override public void onCreateFailure(String err) { }
        @Override public void onSetFailure(String err) { }
    }

    private static String candType(RTCStats st) {
        if (st == null || st.getMembers() == null) return "?";
        Object v = st.getMembers().get("candidateType");
        return v instanceof String && !((String) v).isEmpty() ? (String) v : "?";
    }

    private static long numLong(Object o) {
        return o instanceof Number ? ((Number) o).longValue() : 0L;
    }

    private static double numDouble(Object o) {
        return o instanceof Number ? ((Number) o).doubleValue() : 0.0;
    }

    private static boolean truthy(Object o) {
        if (o instanceof Boolean) return (Boolean) o;
        if (o instanceof Number) return ((Number) o).intValue() != 0;
        if (o == null) return false;
        String s = String.valueOf(o).trim();
        return "1".equals(s) || "true".equalsIgnoreCase(s);
    }

    private static String safeStr(String s) {
        return s == null || s.isEmpty() ? "?" : s;
    }

    private static String shortErr(Throwable t) {
        if (t == null) return "?";
        String m = t.getMessage();
        String cls = t.getClass().getSimpleName();
        return (m == null || m.isEmpty()) ? cls : cls + ": " + m;
    }
}
