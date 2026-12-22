package shop.blueroblox.app;

import android.content.Context;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Log;
import android.view.View;

import org.json.JSONArray;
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

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.lang.reflect.Method;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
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
    static final String PREF_REMOTE_KEY = "cb_rtc_remote";           // 06/12b: công tắc từ xa lưu từ app.json ("rtc": false / 0)

    private static final int MAX_DC_PAYLOAD = 60_000;
    private static final long ICE_GATHER_WAIT_MS = 1_200L;
    private static final long OFFER_TIMEOUT_MS = 6_000L;
    private static final long OFFER_TCP_GRACE_MS = 2_000L;
    private static final long STALL_TIMEOUT_MS = 2_500L;
    private static final long STATS_FRESH_MS = 4_500L;
    private static final long SRV_AFTER_MS = 1_000L;                 // 06/12g: máy chủ gửi khung sau khung cuối app nhận ≥ 1 giây…
    private static final long SRV_ARRIVE_MS = 1_000L;                // …và khung đó lẽ ra đã tới ≥ 1 giây → mới tính đứng hình UDP
    private static final long FOREGROUND_GRACE_MS = 3_000L;
    private static final long HEALTHY_RESET_MS = 60_000L;
    private static final long TICK_MS = 1_000L;
    private static final long[] RETRY_BACKOFF_MS = {15_000L, 60_000L, 300_000L};

    // 22/12: đệm chống giật tự chỉnh (giống web play.html rtcSetJB / rtcAdjJB), sàn 10 ms (không bao giờ về 0)
    private static final int JB_MIN_MS = 10;
    private static final int JB_MAX_MS = 200;
    private static final int JB_INIT_CELL_MS = 40;
    private static final int JB_INIT_WIFI_MS = 20;
    private static final int JB_CAP_CELL = 60;
    private static final int JB_CAP_CELL_HI = 100;
    private static final int JB_CAP_WIFI = 35;
    private static final int JB_CAP_WIFI_HI = 70;
    private static final double JB_MIN_SEC = 0.010;
    private static final double JB_MAX_SEC = 0.200;
    private static volatile boolean jbMethodChecked = false;
    private static volatile boolean jbUnsupported = false;
    private static volatile Method jbSetDelayMethod = null;

    // ---- dùng chung toàn tiến trình (khởi tạo lười trên luồng nền "BRS-rtc") ----
    private static final Object FACTORY_LOCK = new Object();
    private static volatile boolean factoryStarted = false;          // 06/12b: đã đưa việc nạp lên BRS-rtc (tránh warmup gọi trùng)
    private static volatile boolean factoryDone = false;             // 06/12b: chỉ true SAU KHI nạp xong (thành công hoặc lỗi)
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

    /** Tuỳ chọn cục bộ trong SharedPreferences("control"), khoá "cb_rtc" (mặc định bật). */
    static boolean isLocalEnabled(Context c) {
        if (c == null) return true;
        try {
            return c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).getBoolean(PREF_KEY, true);
        } catch (Throwable ignored) {
            return true;
        }
    }

    /** 06/12b: Công tắc từ xa trong SharedPreferences("control"), khoá "cb_rtc_remote" từ app.json (mặc định bật). */
    static boolean isRemoteEnabled(Context c) {
        if (c == null) return true;
        try {
            return c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).getBoolean(PREF_REMOTE_KEY, true);
        } catch (Throwable ignored) {
            return true;
        }
    }

    /** Tuỳ chọn bật/tắt đường UDP: cả cục bộ ("cb_rtc") và từ xa ("cb_rtc_remote") đều phải bật (mặc định true). */
    static boolean isEnabled(Context c) {
        return isLocalEnabled(c) && isRemoteEnabled(c);
    }

    /** 06/12b: Lưu công tắc từ xa từ app.json ("rtc": false hoặc 0 → tắt đường UDP; thiếu trường → bật như cũ). */
    static void applyRemoteConfig(Context c, JSONObject appJson) {
        if (c == null || appJson == null) return;
        boolean allow = remoteRtcFromJson(appJson);
        try {
            c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE)
                    .edit().putBoolean(PREF_REMOTE_KEY, allow).apply();
        } catch (Throwable ignored) { }
    }

    /** 06/12b: Đọc app.json ở nền để cập nhật công tắc từ xa (dùng cho bản CH Play vốn không tải app.json để tự cập nhật). */
    static void refreshRemoteConfig(Context c) {
        if (c == null) return;
        final Context appCtx = c.getApplicationContext();
        String[] bases = {Api.WEB + "/download", Api.GH_DL};
        for (String base : bases) {
            HttpURLConnection conn = null;
            try {
                conn = (HttpURLConnection) new URL(base + "/app.json?t=" + System.currentTimeMillis()).openConnection();
                conn.setConnectTimeout(5000);
                conn.setReadTimeout(8000);
                conn.setUseCaches(false);
                if (conn.getResponseCode() != 200) continue;
                try (InputStream in = conn.getInputStream()) {
                    ByteArrayOutputStream bo = new ByteArrayOutputStream();
                    byte[] buf = new byte[4096];
                    int n;
                    while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
                    JSONObject j = new JSONObject(new String(bo.toByteArray(), StandardCharsets.UTF_8));
                    if (j.optLong("code", 0) > 0) {
                        applyRemoteConfig(appCtx, j);
                        return;
                    }
                }
            } catch (Throwable ignored) {
            } finally {
                if (conn != null) { try { conn.disconnect(); } catch (Throwable ignored) { } }
            }
        }
    }

    private static boolean remoteRtcFromJson(JSONObject j) {
        if (j == null || !j.has("rtc") || j.isNull("rtc")) return true;
        Object o = j.opt("rtc");
        if (o instanceof Boolean) return (Boolean) o;
        if (o instanceof Number) return ((Number) o).intValue() != 0;
        String s = String.valueOf(o).trim();
        return !("0".equals(s) || "false".equalsIgnoreCase(s));
    }

    static void setEnabled(Context c, boolean on) {
        if (c == null) return;
        try {
            c.getApplicationContext().getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).edit().putBoolean(PREF_KEY, on).apply();
        } catch (Throwable ignored) { }
    }

    /** 06/12b: True nếu thư viện WebRTC chưa nạp xong hoặc đã nạp thành công (không trả false nhầm lúc đang nạp). */
    static boolean isSupported() {
        return RtcLib.maybeReady() && (!factoryDone || factoryOk);      // 06/12f: bản web chưa tải bộ UDP (.so) → false (đi TCP, tải nền)
    }

    /** Khởi tạo trước thư viện WebRTC ở luồng nền (không chặn UI) để WELCOME về là mở được ngay. */
    static void warmup(Context c) {
        if (c == null || factoryDone || factoryStarted || !isEnabled(c)) return;
        factoryStarted = true;
        final Context app = c.getApplicationContext();
        worker().post(() -> ensureFactory(app));
    }

    /** Khởi tạo lười PeerConnectionFactory + EglBase dùng chung. Bắt Throwable để máy thiếu .so / x86 lạ tự về TCP. */
    private static boolean ensureFactory(Context app) {
        if (factoryDone) return factoryOk;
        synchronized (FACTORY_LOCK) {
            if (factoryDone) return factoryOk;
            factoryStarted = true;
            if (!RtcLib.prepare(app)) {                              // 06/12f: bản web — bộ UDP chưa tải xong (đang tải nền) → TCP lần này, không chốt "lỗi"
                factoryStarted = false;
                Log.i(TAG, "06/12f: chưa có bộ UDP, đi TCP lần này: " + RtcLib.why());
                return false;
            }
            EglBase egl = null;
            AudioDeviceModule adm = null;
            try {
                PeerConnectionFactory.InitializationOptions.Builder ib = PeerConnectionFactory.InitializationOptions.builder(app)
                        .setFieldTrials("WebRTC-Video-LowLatencyDecoding/Enabled/WebRTC-Bwe-LossBasedBweV2/Enabled:true/WebRTC-ZeroPlayoutDelay/min_pacing:0ms,max_decode_queue_size:3/")
                        .setEnableInternalTracer(false);
                org.webrtc.NativeLibraryLoader ld = RtcLib.loader();        // 06/12f: bộ UDP đã tải (files/webrtc) — null = nạp từ APK như cũ
                if (ld != null) ib.setNativeLibraryLoader(ld);
                PeerConnectionFactory.initialize(ib.createInitializationOptions());
                if ((app.getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
                    try { org.webrtc.Logging.enableLogToDebugOutput(org.webrtc.Logging.Severity.LS_INFO); } catch (Throwable ignored) { }   // 06/12g: chỉ bản thử (debuggable) — nhật ký gốc WebRTC ra logcat
                }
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
                Log.i(TAG, "06/12a: đã nạp WebRTC (DefaultVideoDecoderFactory)" + (ld != null ? " · 06/12f: bộ UDP tải về" : " · có sẵn trong APK"));
            } catch (Throwable t) {
                factoryOk = false;
                initErr = shortErr(t);
                Log.w(TAG, "06/12a: không nạp được WebRTC, chạy TCP như cũ: " + initErr);
                if (adm != null) { try { adm.release(); } catch (Throwable ignored) { } }
                if (egl != null) { try { egl.release(); } catch (Throwable ignored) { } }
            } finally {
                factoryDone = true;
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
    private volatile boolean switchPosted = false;                   // 06/12b: đã gửi lệnh bật "on" sang luồng BRS-rtc (đủ 3 khung)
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
    private DataChannel dcFast;                                      // 14/12a · #144: kênh unordered (in_fast) cho TOUCH MOVE trên 4G/5G
    private JSONArray srvIce;                                        // 14/12a · #144: iceServers (TURN / TURNS TLS / Cloudflare TURN) máy chủ cấp
    private boolean srvRelay = false;                                // 14/12a · #144: ép RELAY khi 4G/5G hoặc reice
    private VideoTrack videoTrack;
    private VideoSink frameSink;
    private RtpReceiver videoReceiver;                               // 22/12: RtpReceiver luồng video để gọi setJitterBufferMinimumDelay qua reflection
    private int jbTargetMs = JB_INIT_WIFI_MS;
    private int jbAppliedMs = -1;
    private int jbGood = 0;
    private int jbTick = 0;
    private final List<Integer> jbFrzAt = new ArrayList<>();
    private boolean waitingIce = false;
    private Runnable iceTimeoutTask;
    private long startAt = 0L;
    private long offerAt = 0L;
    private int nextOfferId = 0;                                     // 06/12b: số tăng dần gắn vào mỗi offer ("id": N)
    private int curOfferId = 0;                                      // 06/12b: id của offer hiện tại (0 = chưa gửi)
    private boolean answerApplied = false;                           // 06/12b: đã áp answer cho offer hiện tại
    private boolean statsBusy = false;
    private boolean havePrevStats = false;
    private long prevBytes = 0L, prevFrz = 0L, prevLost = 0L, prevJbn = 0L;
    private long prevFr = 0L, prevFd = 0L, prevFdr = 0L, prevNack = 0L, prevPli = 0L, prevPk = 0L, prevPdis = 0L;   // 06/12g: khung nhận / giải mã / bỏ · NACK / PLI
    private double prevJbd = 0.0;
    private boolean tickRunning = false;
    private final Runnable tickTask = this::tick;

    // Mặt vẽ WebRTC (tạo lười khi UDP thật sự bật, chỉ thao tác vòng đời trên luồng giao diện)
    private volatile SurfaceViewRenderer renderer;
    // 11/12a · #74: cỡ khung UDP (đã xoay) đã báo StreamView trong phiên này — 0 = chưa (đặt lại mỗi lần đóng PeerConnection)
    private volatile int rtcFrameW = 0, rtcFrameH = 0;

    RtcLink(Context c, StreamView screen) {
        this.app = c.getApplicationContext();
        this.view = screen;
    }

    /** Gắn vào phiên StreamClient mới (hoặc phiên nhận lại từ StreamPool). Gọi trên luồng giao diện. */
    void attach(StreamClient c) {
        if (released) return;
        StreamClient old = client;
        if (old == c) return;
        if (old != null) {
            old.onRtcFallbackToTcp();                                // 06/12b: xả ngón / phím đang giữ trên DC (nếu có) qua TCP trước khi tách
            old.setRtcBridge(null);
        }
        client = c;
        if (c != null) c.setRtcBridge(this);
        seq++;
        boolean wasOn = on;
        on = false;
        if (wasOn) exitRtcUiAsync();
        rtcH.post(() -> {
            serverWants = false;
            srvIce = null;
            srvRelay = false;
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
        if (old != null) {
            old.onRtcFallbackToTcp();                                // 06/12b: đỗ nền / đóng màn → xả ngón / phím đang giữ trên DC qua TCP trước
            if (sendOff && had && old.isLive()) {
                sendOffMsg(old, why);
            }
            old.setRtcBridge(null);
        }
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
        final JSONArray iceArr = welcome.optJSONArray("ice");
        final boolean relFlag = truthy(welcome.opt("relay"));
        rtcH.post(() -> {
            if (released || client != c) return;
            serverWants = want;
            srvIce = iceArr;
            srvRelay = relFlag;
            if (!want) {
                lastWhy = "";
                stopTick();
                closePcInternal();
                return;
            }
            if (!factoryDone && isEnabled(app)) {
                ensureFactory(app);                                  // 06/12b: chưa nạp xong thư viện WebRTC → chờ nạp xong trên BRS-rtc rồi mới mở
                if (released || client != c) return;
            }
            if (!isSupported()) {
                stopTick();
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

    /** 06/12h: RTT cặp ICE đang dùng (ms, từ currentRoundTripTime) — StreamClient hiện số này thay ping TCP khi hình đi UDP. */
    @Override public int rtcRttMs() {
        return (on && !released) ? rttMs : -1;
    }

    /** 06/12b: True khi đường UDP đang bật và DataChannel "in" đang OPEN (cho bộ định tuyến thao tác ở StreamClient). */
    @Override public boolean isRtcDcOpen() {
        if (!on || released) return false;
        synchronized (dcLock) {
            DataChannel ch = dc;
            if (!on || ch == null) return false;
            try {
                return ch.state() == DataChannel.State.OPEN;
            } catch (Throwable ignored) {
                return false;
            }
        }
    }

    /** 06/12b: Thời điểm (uptimeMillis) nhận khung UDP gần nhất (0 = chưa có). */
    @Override public long lastRtcFrameAt() {
        return lastFrameAt;
    }

    /** 06/12b: FPS máy chủ báo trong S_STATS gần nhất (< 4,5 giây); -1 nếu chưa có / đã cũ. */
    @Override public double serverFps() {
        StreamClient c = client;
        if (c == null) return -1.0;
        JSONObject ss = c.lastServerStats();
        if (ss == null) return -1.0;
        long age = SystemClock.uptimeMillis() - c.lastServerStatsAt();
        if (age < 0L || age >= STATS_FRESH_MS) return -1.0;
        return ss.optDouble("fps", -1.0);
    }

    /** Gửi thao tác chạm / phím / chữ / cuộn / lệnh / dán qua DataChannel "in" (định dạng [u8 loại][dữ liệu], ≤ 60000 byte). */
    @Override public boolean sendRtcInput(int type, byte[] payload) {
        if (!on || released) return false;
        int plen = payload == null ? 0 : payload.length;
        if (plen > MAX_DC_PAYLOAD) return false;
        synchronized (dcLock) {
            boolean useFast = type == StreamClient.C_TOUCH && plen > 0 && payload[0] == 2 && dcFast != null;
            DataChannel ch = useFast ? dcFast : dc;
            if (useFast) {
                try { if (ch.state() != DataChannel.State.OPEN) ch = dc; } catch (Throwable ignored) { ch = dc; }
            }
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
        if (!isRemoteEnabled(app)) {
            return Ui.L("Đường UDP: tắt — đã tắt từ xa", "UDP path: off — disabled remotely");
        }
        if (!isLocalEnabled(app)) {
            return Ui.L("Đường UDP: tắt — đã tắt trong cài đặt", "UDP path: off — disabled in settings");
        }
        if (!RtcLib.maybeReady()) {                                  // 06/12f: bản web — bộ UDP đang tải lần đầu / CPU lạ
            return Ui.L("Đường UDP: tắt — ", "UDP path: off — ") + RtcLib.why();
        }
        if (factoryDone && !factoryOk) {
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
            List<PeerConnection.IceServer> ice = new ArrayList<>();
            boolean hasTurn = false;
            boolean hasTurnTcp = false;
            if (srvIce != null && srvIce.length() > 0) {
                for (int i = 0; i < srvIce.length(); i++) {
                    JSONObject o = srvIce.optJSONObject(i);
                    if (o == null) continue;
                    List<String> urls = new ArrayList<>();
                    JSONArray ua = o.optJSONArray("urls");
                    if (ua != null) {
                        for (int j = 0; j < ua.length(); j++) {
                            String u = ua.optString(j, "").trim();
                            if (!u.isEmpty()) urls.add(u);
                        }
                    } else {
                        String u = o.optString("urls", "").trim();
                        if (!u.isEmpty()) urls.add(u);
                    }
                    if (urls.isEmpty()) continue;
                    for (String u : urls) {
                        String ul = u.toLowerCase(Locale.ROOT);
                        if (ul.startsWith("turn:") || ul.startsWith("turns:")) hasTurn = true;
                        if (ul.startsWith("turns:") || ul.contains("transport=tcp")) hasTurnTcp = true;
                    }
                    PeerConnection.IceServer.Builder b = PeerConnection.IceServer.builder(urls);
                    String un = o.optString("username", "").trim();
                    String cr = o.optString("credential", "").trim();
                    if (!un.isEmpty()) { b.setUsername(un); b.setPassword(cr); }
                    ice.add(b.createIceServer());
                }
            }
            if (ice.isEmpty()) {
                ice.add(PeerConnection.IceServer.builder("stun:stun.l.google.com:19302").createIceServer());
                ice.add(PeerConnection.IceServer.builder("stun:stun.cloudflare.com:3478").createIceServer());
            }
            PeerConnection.RTCConfiguration cfg = new PeerConnection.RTCConfiguration(ice);
            cfg.sdpSemantics = PeerConnection.SdpSemantics.UNIFIED_PLAN;
            cfg.bundlePolicy = PeerConnection.BundlePolicy.MAXBUNDLE;
            cfg.rtcpMuxPolicy = PeerConnection.RtcpMuxPolicy.REQUIRE;
            cfg.continualGatheringPolicy = PeerConnection.ContinualGatheringPolicy.GATHER_CONTINUALLY;
            cfg.iceCandidatePoolSize = 1;
            cfg.tcpCandidatePolicy = hasTurnTcp ? PeerConnection.TcpCandidatePolicy.ENABLED : PeerConnection.TcpCandidatePolicy.DISABLED;
            if (srvRelay && hasTurn) {
                cfg.iceTransportsType = PeerConnection.IceTransportsType.RELAY;
            }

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
        switchPosted = false;
        offerSent = false;
        curOfferId = 0;
        answerApplied = false;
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
            initJbInternal(tr != null ? tr.getReceiver() : null);

            DataChannel.Init dcInit = new DataChannel.Init();
            dcInit.ordered = true;
            DataChannel newDc = newPc.createDataChannel("in", dcInit);
            DataChannel.Init fastInit = new DataChannel.Init();
            fastInit.ordered = false;
            fastInit.maxRetransmits = 0;
            DataChannel newDcFast = null;
            try { newDcFast = newPc.createDataChannel("in_fast", fastInit); } catch (Throwable ignored) { }
            synchronized (dcLock) {
                dc = newDc;
                dcFast = newDcFast;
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
        if (my != seq || pc != curPc || released || offerSent) return;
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
            int oid = ++nextOfferId;                                 // 06/12b: gắn id tăng dần vào offer để lọc answer/err trễ
            JSONObject j = new JSONObject().put("t", "offer").put("sdp", ld.description).put("id", oid);
            if (!c.sendRtc(j)) {
                closePcInternal();
                return;
            }
            curOfferId = oid;
            offerAt = SystemClock.uptimeMillis();
            offerSent = true;
            Log.i(TAG, "06/12b: đã gửi offer UDP #" + oid + " (" + ld.description.length() + " byte)");
        } catch (Throwable t) {
            downInternal("gửi offer · " + shortErr(t), false);
        }
    }

    private boolean matchesOfferId(JSONObject j) {
        if (!j.has("id") || j.isNull("id")) return true;             // 06/12b: máy chủ hiện chưa trả id → thiếu id vẫn nhận như cũ
        return j.optInt("id", -1) == curOfferId;
    }

    private void handleServerMsg(JSONObject j) {
        if (released || j == null) return;
        String t = j.optString("t", "");
        if ("reice".equals(t)) {                                     // 14/12a · #144: máy chủ phát hiện P2P bị bóp → chuyển nóng sang Relay 4G/5G
            JSONArray ia = j.optJSONArray("ice");
            if (ia != null && ia.length() > 0) srvIce = ia;
            srvRelay = j.optBoolean("relay", true);
            nextRetryAt = 0L;
            if (canStartInternal()) startInternal();
            return;
        }
        if ("down".equals(t)) {
            if (pc != null) downInternal("máy chủ: " + j.optString("why", "?"), true);
            return;
        }
        if (pc == null) return;
        if ("err".equals(t)) {
            if (!offerSent || !matchesOfferId(j)) return;            // 06/12b: bỏ qua err trễ của offer cũ
            downInternal("máy chủ: " + j.optString("why", "?"), true);
            return;
        }
        if ("answer".equals(t)) {
            if (!offerSent || answerApplied || !matchesOfferId(j)) return;   // 06/12b: bỏ qua answer trễ / trùng / sai id
            String sdp = j.optString("sdp", "");
            if (sdp.isEmpty()) return;
            answerApplied = true;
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

    private void attachRemoteTrack(int my, RtpReceiver rx, MediaStreamTrack track) {
        if (my != seq || pc == null || released) return;
        if (!(track instanceof VideoTrack)) return;
        if (rx != null && rx != videoReceiver) {
            videoReceiver = rx;
            jbAppliedMs = -1;
        }
        if (videoReceiver != null) applyJbDelay(jbTargetMs);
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
            // 14/12b: đủ khung đầu tiên (n >= 1) → bật ngay đường UDP (nhanh hơn 300–500 ms so với chờ 3 khung)
            if (n >= 1L && !switchPosted) {
                switchPosted = true;
                final long at = now;
                rtcH.post(() -> activateRtcInternal(my, at));
            }
            return;
        }

        StreamClient c = client;
        if (c != null) c.noteRtcFrame();
        if (fails > 0 && now - onAt > HEALTHY_RESET_MS) fails = 0;

        // 11/12a · #74: cỡ hình của StreamView theo ĐÚNG khung UDP đang vẽ (khung đầu mỗi phiên + mỗi lần đổi, vd máy xoay lúc đi UDP)
        // → giữ tỉ lệ / tự động kéo tính đúng. Không trông vào onFrameResolutionChanged của mặt vẽ (nó nhớ cỡ của phiên trước).
        int fw = frame.getRotatedWidth(), fh = frame.getRotatedHeight();
        if (fw > 0 && fh > 0 && (fw != rtcFrameW || fh != rtcFrameH)) {
            rtcFrameW = fw;
            rtcFrameH = fh;
            main.post(() -> {
                if (!released && on && my == seq) view.setVideoSize(fw, fh);    // cùng cỡ thì setVideoSize tự bỏ qua
            });
        }

        SurfaceViewRenderer r = renderer;
        if (r != null) {
            try { r.onFrame(frame); } catch (Throwable ignored) { }
        }
    }

    /** 06/12b: chạy trên luồng BRS-rtc — kiểm chắc kết nối còn sống (my == seq && pc != null) rồi mới bật "on", gửi "on" và chuyển UI. */
    private void activateRtcInternal(int my, long at) {
        if (released || my != seq || pc == null || on) return;
        StreamClient c = client;
        if (c == null || !c.isLive()) return;
        on = true;
        onAt = at;
        long ms = Math.max(0L, at - startAt);
        c.clearPendingAck();
        try { c.sendRtc(new JSONObject().put("t", "on").put("ms", ms)); } catch (Throwable ignored) { }
        Log.i(TAG, "06/12b: chuyển sang đường UDP sau " + ms + " ms");
        enterRtcUiAsync(my);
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

        if (!isEnabled(app)) {                                       // 06/12b: công tắc từ xa / cục bộ vừa tắt → về TCP ngay
            if (pc != null) downInternal(Ui.L("đã tắt đường UDP", "UDP disabled"), false);
            stopTick();
            return;
        }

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
            long ssAt = c.lastServerStatsAt();
            long ssAge = now - ssAt;
            boolean fresh = ss != null && ssAge >= 0L && ssAge < STATS_FRESH_MS;
            boolean sending;
            if (fresh && ss.has("la")) {
                // 06/12g: máy chủ báo khung cuối đi UDP cách lúc gửi số liệu "la" giây → chỉ tính đứng hình khi máy chủ đã gửi khung
                // SAU khung cuối app nhận ≥ 1 giây mà khung đó (lẽ ra đã tới ≥ 1 giây) không tới. Điện thoại thật màn đứng yên gửi khung
                // từng đợt (S10: 0,25–2,5 khung/giây) → số "fps ≥ 3" của đợt trước làm app tưởng đứng hình rồi về TCP oan.
                long srvLast = ssAt - Math.round(ss.optDouble("la", 0.0) * 1000.0);
                sending = srvLast - lastFrameAt > SRV_AFTER_MS && now - srvLast > SRV_ARRIVE_MS;
            } else {
                sending = fresh && ss.optDouble("fps", 0.0) >= 3.0;     // máy chủ cũ chưa báo "la"
            }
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
        long fr = numLong(im.get("framesReceived"));
        long fd = numLong(im.get("framesDecoded"));
        long fdr = numLong(im.get("framesDropped"));
        long nack = numLong(im.get("nackCount"));
        long pli = numLong(im.get("pliCount"));
        long pk = numLong(im.get("packetsReceived"));
        long pdis = numLong(im.get("packetsDiscarded"));
        double fps = numDouble(im.get("framesPerSecond"));
        double jitMs = Math.max(0.0, numDouble(im.get("jitter")) * 1000.0);

        boolean had = havePrevStats;
        long oBytes = prevBytes, oFrz = prevFrz, oLost = prevLost, oJbn = prevJbn;
        long oFr = prevFr, oFd = prevFd, oFdr = prevFdr, oNack = prevNack, oPli = prevPli, oPk = prevPk, oPdis = prevPdis;
        double oJbd = prevJbd;
        havePrevStats = true;
        prevBytes = bytes;
        prevFrz = frz;
        prevLost = lost;
        prevJbn = jbn;
        prevJbd = jbd;
        prevFr = fr; prevFd = fd; prevFdr = fdr; prevNack = nack; prevPli = pli; prevPk = pk; prevPdis = pdis;

        if (!had || !on) return;

        StreamClient c = client;
        if (c == null || !c.isLive()) return;
        long dBytes = Math.max(0L, bytes - oBytes);
        if (dBytes > 0L) c.noteRtcBytes(dBytes);

        long dFrz = Math.max(0L, frz - oFrz);
        long dLost = Math.max(0L, lost - oLost);
        long dFdr = Math.max(0L, fdr - oFdr);
        long dNack = Math.max(0L, nack - oNack);
        long dPk = Math.max(0L, pk - oPk);
        long dJn = jbn - oJbn;
        long jbMs = dJn > 0L ? Math.max(0L, Math.round(1000.0 * (jbd - oJbd) / dJn)) : 0L;

        double lossRate = 0.0;
        if (dLost + dPk > 0L) {
            double lrLost = (double) dLost / (double) (dLost + dPk);
            double lrNack = dPk > 0L ? (double) dNack / (double) dPk : 0.0;
            lossRate = Math.max(lrLost, lrNack);
        }
        adjJb(jitMs, dFrz, lossRate, dFdr, rttMs > 0 ? rttMs : 0);

        try {
            JSONObject j = new JSONObject()
                    .put("t", "st")
                    .put("fps", Math.round(fps * 10.0) / 10.0)
                    .put("frz", dFrz)
                    .put("lost", dLost)
                    .put("jb", jbMs)
                    .put("jb_t", jbTargetMs)
                    .put("rtt", rttMs >= 0 ? rttMs : JSONObject.NULL)
                    .put("pair", pair)
                    .put("fr", Math.max(0L, fr - oFr))                // 06/12g: khung ghép xong từ gói RTP trong nhịp này
                    .put("fd", Math.max(0L, fd - oFd))                // … bộ giải mã đã xuất (fr > fd lâu = bộ giải mã giữ khung)
                    .put("fdr", dFdr)
                    .put("nk", dNack)
                    .put("pli", Math.max(0L, pli - oPli))
                    .put("pk", dPk)                                   // 06/12g: gói RTP nhận trong nhịp (pk > 0 mà fr = 0 = có gói, không ghép được khung)
                    .put("pdis", Math.max(0L, pdis - oPdis));
            c.sendRtc(j);
        } catch (Throwable ignored) { }
    }

    /** 22/12: phân biệt 4G/5G bằng đúng hàm dò loại mạng sẵn có của app (StreamClient.netTag). */
    private boolean isCellNet() {
        return "c".equals(StreamClient.netTag(app));
    }

    /** 22/12: khởi tạo đệm chống giật khi mở kết nối mới (4G 40 ms · Wi-Fi 20 ms, sàn 10 ms). */
    private void initJbInternal(RtpReceiver rx) {
        videoReceiver = rx;
        jbTargetMs = isCellNet() ? JB_INIT_CELL_MS : JB_INIT_WIFI_MS;
        jbAppliedMs = -1;
        jbGood = 0;
        jbTick = 0;
        jbFrzAt.clear();
        if (rx != null) applyJbDelay(jbTargetMs);
    }

    /** 22/12: tự chỉnh đệm chống giật mỗi nhịp ~1 giây theo jitter / mất gói / đứng hình / RTT (giống web play.html rtcAdjJB), sàn 10 ms. */
    private void adjJb(double jitMs, long dFrz, double lossRate, long dDrp, int rtt) {
        boolean mob = isCellNet();
        int c0 = mob ? JB_CAP_CELL : JB_CAP_WIFI;
        int c1 = mob ? JB_CAP_CELL_HI : JB_CAP_WIFI_HI;
        jbTick++;
        if (dFrz > 0L && jbTargetMs >= c0 && (jitMs > 8.0 || lossRate > 0.003)) {
            jbFrzAt.add(jbTick);
        }
        while (!jbFrzAt.isEmpty() && jbTick - jbFrzAt.get(0) >= 30) {
            jbFrzAt.remove(0);
        }
        int cap = jbFrzAt.size() >= 2 ? c1 : c0;
        int njb = jbTargetMs;
        boolean lossy = lossRate > 0.01;
        if (jitMs > 15.0 || lossy || (dFrz > 0L && (jitMs > 8.0 || lossRate > 0.003))) {
            int want = (int) Math.round(mob ? jitMs * 3.0 + 20.0 : jitMs * 2.5 + 15.0);
            if (lossy && rtt > 0) {
                int rttWant = (int) Math.round(mob ? rtt * 1.2 + jitMs * 2.0 + 20.0 : rtt * 1.1 + jitMs * 1.8 + 15.0);
                if (rttWant > want) want = rttWant;
            }
            njb = Math.min(cap, Math.max(njb, want));
            if (dFrz > 0L) njb = Math.min(cap, njb + (mob ? 30 : 20));
            jbGood = 0;
        } else if (dDrp > 0L) {
            jbGood = 0;
        } else {
            jbGood++;
            if (jbGood >= (mob ? 5 : 3)) {
                jbGood = 0;
                njb = Math.max(JB_MIN_MS, njb - (mob ? 20 : 15));
            }
        }
        njb = Math.max(JB_MIN_MS, Math.min(JB_MAX_MS, njb));
        if (njb != jbTargetMs) {
            jbTargetMs = njb;
            applyJbDelay(jbTargetMs);
        }
    }

    private static Method resolveJbMethod(Class<?> cls) {
        try {
            return cls.getMethod("setJitterBufferMinimumDelay", Double.class);
        } catch (NoSuchMethodException ignored) { }
        try {
            return cls.getMethod("setJitterBufferMinimumDelay", double.class);
        } catch (NoSuchMethodException ignored) { }
        return null;
    }

    /** 22/12: gọi RtpReceiver.setJitterBufferMinimumDelay(seconds) qua reflection, kẹp 0.010..0.200 s; không có hàm → tắt êm & log 1 lần. */
    private void applyJbDelay(int ms) {
        if (jbUnsupported) return;
        RtpReceiver rx = videoReceiver;
        if (rx == null) return;
        int clampedMs = Math.max(JB_MIN_MS, Math.min(JB_MAX_MS, ms));
        if (clampedMs == jbAppliedMs) return;
        if (!jbMethodChecked) {
            jbMethodChecked = true;
            Method m = resolveJbMethod(rx.getClass());
            if (m == null) {
                jbUnsupported = true;
                Log.i(TAG, "22/12: RtpReceiver không có setJitterBufferMinimumDelay — tắt tự chỉnh đệm");
                return;
            }
            jbSetDelayMethod = m;
        }
        Method m = jbSetDelayMethod;
        if (m == null || jbUnsupported) return;
        double sec = Math.max(JB_MIN_SEC, Math.min(JB_MAX_SEC, clampedMs / 1000.0));
        try {
            m.invoke(rx, sec);
            jbAppliedMs = clampedMs;
            Log.d(TAG, "22/12: setJitterBufferMinimumDelay=" + String.format(Locale.US, "%.3f", sec) + "s (" + clampedMs + " ms)");
        } catch (Throwable t) {
            jbUnsupported = true;
            Log.w(TAG, "22/12: lỗi setJitterBufferMinimumDelay, tắt tự chỉnh đệm: " + shortErr(t));
        }
    }

    // ================================================================ Lùi về TCP & đóng sạch

    private void downInternal(String why, boolean fromServer) {
        boolean wasOn = on;
        boolean hadPc = pc != null;
        StreamClient c = client;
        closePcInternal();
        if (!wasOn && c != null) c.onRtcFallbackToTcp();             // 06/12b: (khi wasOn=true closePcInternal đã xả) đảm bảo xả DC về TCP
        if (hadPc && !fromServer && c != null && c.isLive()) {
            sendOffMsg(c, why);
        }
        if (wasOn && c != null && c.isLive()) {
            c.requestKeyframeNow();
        }
        if (hadPc) {
            if (srvRelay && !wasOn) {
                // 14/12b: ép RELAY thất bại trước khi lên hình → lập tức hạ về ALL (P2P + TURN + frp) thử lại ngay, không kẹt TCP
                srvRelay = false;
                nextRetryAt = 0L;
                lastWhy = why == null ? "" : why;
                Log.w(TAG, "14/12b: RELAY chưa lên hình (" + lastWhy + ") → thử lại ALL ngay");
                if (canStartInternal()) startInternal();
                return;
            }
            fails++;
            long wait = RETRY_BACKOFF_MS[Math.min(fails - 1, RETRY_BACKOFF_MS.length - 1)];
            nextRetryAt = SystemClock.uptimeMillis() + wait;
        }
        lastWhy = why == null ? "" : why;
        Log.w(TAG, "06/12a: UDP -> TCP: " + lastWhy);
    }

    private void closePcInternal() {
        boolean wasOn = on;
        seq++;
        waitingIce = false;
        cancelIceTimer();
        on = false;
        switchPosted = false;
        hasPc = false;
        offerSent = false;
        curOfferId = 0;
        answerApplied = false;
        frameCount = 0L;
        lastFrameAt = 0L;
        offerAt = 0L;
        havePrevStats = false;
        statsBusy = false;
        rttMs = -1;
        pcState = "";
        rtcFrameW = 0;                                               // 11/12a: phiên UDP sau báo lại cỡ khung đầu cho StreamView
        rtcFrameH = 0;

        VideoTrack vt = videoTrack;
        VideoSink fs = frameSink;
        videoTrack = null;
        frameSink = null;
        videoReceiver = null;
        jbAppliedMs = -1;
        jbGood = 0;
        jbTick = 0;
        jbFrzAt.clear();
        if (vt != null && fs != null) {
            try { vt.removeSink(fs); } catch (Throwable ignored) { }
        }

        DataChannel oldDc;
        DataChannel oldDcFast;
        synchronized (dcLock) {
            oldDc = dc;
            oldDcFast = dcFast;
            dc = null;
            dcFast = null;
        }
        if (wasOn) {
            StreamClient c = client;
            if (c != null) c.onRtcFallbackToTcp();                   // 06/12b: lật on true → false → xả ngón / phím giữ trên DC qua TCP ngay
        }
        if (oldDcFast != null) {
            try { oldDcFast.close(); } catch (Throwable ignored) { }
            try { oldDcFast.dispose(); } catch (Throwable ignored) { }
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
        if (wasOn) {
            exitRtcUiAsync();                                        // 06/12b: luôn gọi thoát UI UDP để màn hình về TCP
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
                    SurfaceViewRenderer svr = newRenderer(view.getContext());   // 11/12a · #74: giãn kín ô StreamView đặt (không cắt)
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

    /** 11/12a · #74: mặt vẽ UDP giãn kín ô (FillRenderer). Lớp con không dựng được (không lẽ xảy ra) → SurfaceViewRenderer gốc như cũ
     *  (giữ tỉ lệ bằng cách cắt), UDP vẫn chạy, không văng app. Luồng giao diện. */
    private static SurfaceViewRenderer newRenderer(Context c) {
        try {
            return new FillRenderer(c);
        } catch (Throwable t) {
            Log.w(TAG, "11/12a: không dựng được FillRenderer, dùng SurfaceViewRenderer gốc: " + shortErr(t));
            return new SurfaceViewRenderer(c);
        }
    }

    /**
     * 11/12a · #74: SurfaceViewRenderer vẽ TRỌN khung hình GIÃN kín ô StreamView đặt cho nó — như MediaCodec (SCALE_TO_FIT) của đường
     * TCP — thay vì CẮT cho vừa tỉ lệ ô: kiểu "kéo giãn" không mất mép, chạm chuẩn hoá theo ô là trúng điểm trên máy.
     * SurfaceViewRenderer.onLayout gốc (stream-webrtc-android 1.3.8, đã soi bytecode) chỉ làm 2 việc:
     *   1. eglRenderer.setLayoutAspectRatio(rộng / cao) — EglRenderer cắt khung theo tỉ lệ này; 0 (mặc định) = vẽ trọn khung lên cả mặt vẽ;
     *   2. updateSurfaceSize() — hardware scaler tắt (RtcLink luôn tắt) thì chỉ là getHolder().setSizeFromLayout().
     * Cả thư viện không chỗ nào khác đặt tỉ lệ đó → không gọi super thì nó mãi là 0. Không reflection. Ô cùng tỉ lệ hình (giữ tỉ lệ) vẽ y
     * như cũ. Khung đầu / FPS / release / clearImage / onFrameResolutionChanged vẫn là của SurfaceViewRenderer.
     * Nâng bản stream-webrtc-android → soát lại SurfaceViewRenderer.onLayout.
     */
    static final class FillRenderer extends SurfaceViewRenderer {
        FillRenderer(Context c) { super(c); }

        @Override protected void onLayout(boolean changed, int left, int top, int right, int bottom) {
            getHolder().setSizeFromLayout();
        }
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
            if (tr != null) rtcH.post(() -> attachRemoteTrack(my, receiver, tr));
        }

        @Override public void onTrack(RtpTransceiver transceiver) {
            if (transceiver == null || transceiver.getReceiver() == null) return;
            final RtpReceiver rx = transceiver.getReceiver();
            final MediaStreamTrack tr = rx.track();
            if (tr != null) rtcH.post(() -> attachRemoteTrack(my, rx, tr));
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
