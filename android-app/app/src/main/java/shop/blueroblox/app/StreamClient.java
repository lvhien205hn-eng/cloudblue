package shop.blueroblox.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.util.Base64;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.ByteArrayOutputStream;
import java.io.DataInputStream;
import java.io.EOFException;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.net.Socket;
import java.net.SocketTimeoutException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.security.SecureRandom;
import java.security.cert.CertificateException;
import java.security.cert.X509Certificate;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

import javax.net.ssl.HttpsURLConnection;
import javax.net.ssl.SNIHostName;
import javax.net.ssl.SNIServerName;
import javax.net.ssl.SSLContext;
import javax.net.ssl.SSLParameters;
import javax.net.ssl.SSLPeerUnverifiedException;
import javax.net.ssl.SSLSocket;
import javax.net.ssl.SSLSocketFactory;
import javax.net.ssl.TrustManager;
import javax.net.ssl.X509TrustManager;

/**
 * Phát hình v2 (BRS2 — docs/STREAM-PROTOCOL.md): hỏi máy nằm ở máy chủ nào (cloudphone_endpoint) → nối TLS trực tiếp
 * (LAN trước, rồi IP công khai) hoặc WebSocket qua Cloudflare → HELLO → nhận hình H.264 (đưa thẳng cho bộ giải mã,
 * không qua luồng giao diện) và gửi chạm / phím / chữ về máy.
 *
 * Luồng: "BRS-net" nối + đọc (sống suốt đời client, tự nối lại), "BRS-tx" ghi cho từng phiên (1 hàng đợi, gộp lệnh kéo,
 * PING 2 giây, ACK ~0,1 giây). Mọi lệnh gửi chỉ bỏ vào hàng đợi → không bao giờ chặn luồng giao diện.
 * Listener được gọi trên luồng giao diện; VideoSink được gọi trên luồng mạng.
 */
public final class StreamClient {
    // ---- kiểu tin (xem STREAM-PROTOCOL.md mục 3 + mục 7) ----
    static final int C_HELLO = 0x01, C_TOUCH = 0x10, C_KEY = 0x11, C_TEXT = 0x12, C_SCROLL = 0x13, C_CMD = 0x14, C_PING = 0x15,
            C_QUALITY = 0x16, C_KEYFRAME = 0x17, C_CLIP = 0x18, C_BYE = 0x19, C_ACK = 0x1A, C_MOUSE = 0x1B, C_MACRO = 0x1C, C_AUDIO_CTL = 0x1D,
            C_RTC = 0x1E;   // C_MACRO: máy PC · 05/12c: 0x1D AUDIO_CTL · 06/12a: 0x1E C_RTC (báo hiệu đường UDP WebRTC)
    static final int S_WELCOME = 0x81, S_VIDEO = 0x82, S_SIZE = 0x83, S_CLIP = 0x84, S_PONG = 0x85, S_ERROR = 0x86, S_STATS = 0x87, S_MACRO = 0x88,
            S_AUDIO_INFO = 0x89, S_AUDIO = 0x8A, S_RTC = 0x8B, S_IME = 0x8C;

    public static final int TOUCH_DOWN = 0, TOUCH_UP = 1, TOUCH_MOVE = 2, TOUCH_CANCEL = 3;
    public static final int KEY_DOWN = 0, KEY_UP = 1;

    private static final int MAX_MSG = 8 * 1024 * 1024;
    private static final int DEAD_MS = 6000;                       // 6 giây không nhận được gì = đứt
    private static final long[] BACKOFF = {500, 1000, 2000, 4000, 5000};
    private static final long[] BACKOFF_PREVIEW = {1000, 3000, 8000, 15000, 30000};   // ô xem trước: lỗi thì nối lại thưa dần (đỡ tốn máy chủ)
    private static final SecureRandom RND = new SecureRandom();

    /** Báo cho giao diện (luôn chạy trên luồng giao diện, không gọi nữa sau close()). */
    public interface Listener {
        /** Đang nối: attempt = 0 lần đầu, ≥ 1 là lần nối lại thứ mấy; why = lý do lần trước (có thể rỗng). */
        void onConnecting(int attempt, String why);
        /** Kết quả cloudphone_endpoint (có stream.api cho các lệnh cpapi). */
        void onEndpoint(JSONObject ep);
        /** Máy chủ nhận phiên (WELCOME). direct = TLS trực tiếp, false = WebSocket qua Cloudflare. */
        void onWelcome(JSONObject welcome, boolean direct);
        /** Máy ảo vừa copy chữ. */
        void onClipboard(String text);
        /** Thông số ~1 giây/lần: hình/giây, kbps nhận được, ping (−1 = chưa có), đường đi, STATS của máy chủ (có thể null). */
        void onStats(int fps, int kbps, int pingMs, boolean direct, JSONObject server);
        default void onMacro(JSONObject res) {}
        /** Lỗi tạm (máy chủ báo / mạng) — client tự thử lại. */
        void onProblem(String code, String msg);
        /** 16/11: như onProblem + gợi ý của máy chủ (có thể null): fix = "reboot" → nên hiện nút "Khởi động lại máy" ·
         *  boot = 1 → máy đang được bật lại, cứ chờ (client tự hỏi lại mỗi 5 giây). Mặc định gọi onProblem (ô xem trước không cần). */
        default void onProblemX(String code, String msg, JSONObject extra) { onProblem(code, msg); }
        /** 22/11 · máy PC (agent 22.11b) báo con trỏ đang đứng trong ô nhập chữ (on) / đã rời (off) — báo NGAY khi đổi, không chờ nhịp 1 giây.
         *  pw = ô mật khẩu. Mặc định không làm gì (ô xem trước, màn nhiều máy). */
        default void onRemoteIme(boolean on, boolean pw) { }
        /** 12/12c · #112: bluestream (máy Android cloud / máy thật) báo ô nhập chữ trong máy, đọc 0,3 giây sau cú chạm của khách —
         *  S_IME 0x8C {ime: 1|0, it: inputType Android, n, sq}. Chỉ có khi app đã xin imeWatch (WELCOME có "ime": 1). Mặc định không làm gì. */
        default void onPhoneIme(JSONObject j) { }
        /** Dừng hẳn, không tự nối lại: KICKED, LOGIN (phải đăng nhập lại), AUTH, NOT_YOURS, LOCKED, BAD, NOT_FOUND, NOT_ALLOWED, NOT_ACTIVE, NO_RPC;
         *  ô xem trước thêm: NO_PREVIEW (máy chủ chưa hỗ trợ), PREVIEW_LIMIT (máy đang được xem trước ở quá nhiều nơi). */
        void onStopped(String code, String msg);
    }

    /** 05/12c · H: Nơi nhận âm thanh (Opus). Gọi trên luồng mạng — phải trả về ngay. */
    public interface AudioSink {
        void onAudioInfo(JSONObject info);
        void onAudioFrame(long ptsUs, byte[] buf, int off, int len);
    }

    /** Nơi nhận hình (StreamView). Gọi trên luồng mạng — phải trả về ngay. */
    public interface VideoSink {
        /** WELCOME / SIZE: kích thước hình mới → bỏ trạng thái giải mã cũ, chờ khung khoá có SPS/PPS. */
        void onVideoFormat(int w, int h);
        /** 1 khung H.264 (Annex-B) nằm ở buf[off, off+len). buf không bị dùng lại sau đó (giữ được). */
        void onVideoFrame(byte[] buf, int off, int len, boolean keyframe);
    }

    /** 06/12a: Cầu nối đường hình UDP (WebRTC) — chỉ màn điều khiển 1 máy dùng; xem trước / nhiều máy / máy PC để null. */
    public interface RtcBridge {
        /** True khi hình đang đi UDP (bỏ S_VIDEO TCP, không gửi ACK). */
        boolean isRtcOn();
        /** 06/12b: True khi DataChannel "in" đang OPEN và đường UDP đang bật. */
        boolean isRtcDcOpen();
        /** 06/12b: Thời điểm (uptimeMillis) nhận khung hình UDP gần nhất (0 = chưa có). */
        long lastRtcFrameAt();
        /** 06/12b: FPS máy chủ báo trong S_STATS gần nhất (< 4,5 giây); < 0 nếu chưa có / đã cũ. */
        double serverFps();
        /** Thử gửi thao tác (0x10 0x11 0x12 0x13 0x14 0x18) qua DataChannel "in"; false → đi TCP như cũ. */
        boolean sendRtcInput(int type, byte[] payload);
        /** Nhận tin S_RTC (0x8B) từ máy chủ (gọi trên luồng mạng BRS-net — phải trả về ngay). */
        void onRtcServerMsg(JSONObject msg);
        /** Phiên TCP vừa đóng / sắp nối lại → đóng sạch PeerConnection và về TCP. */
        void onRtcSessionEnd();
        /** 06/12h: RTT (ms) của cặp ICE đang dùng — độ trễ thật của hình + chạm khi đi UDP; < 0 nếu chưa có. */
        int rtcRttMs();
    }

    private final Context app;
    private final SharedPreferences prefs;
    private final String phone;
    private volatile boolean pc = false;            // 21/11: máy PC thật (VPS GPU) — hỏi pc_endpoint, chào máy chủ bằng "pc" thay cho "phone"
    /** 21/11: phiên này điều khiển MÁY PC THẬT (gọi trước start()). */
    public StreamClient setPc(boolean v) { pc = v; return this; }
    private volatile int fpsx = 0;                   // 21.11k: máy PC — khung hình/giây khách tự chọn (0 = theo mức nét)
    public StreamClient fpsx(int v) { fpsx = Math.max(0, Math.min(120, v)); return this; }
    public boolean isPc() { return pc; }
    private volatile Listener ui;                    // 04/12d · đổi được listener khi đậu / nhận lại từ StreamPool
    private final Handler main = new Handler(Looper.getMainLooper());
    private volatile String q;
    private volatile VideoSink sink;
    private volatile AudioSink audioSink;
    private volatile JSONObject lastAudioInfo;      // 05/12c · H: AUDIO_INFO gần nhất — gắn bộ phát mới (nhận lại phiên đậu) thì phát lại cho nó
    private volatile boolean wantAudio = false;      // 05/12c · H: xin máy chủ truyền âm thanh (HELLO audio:1)
    private volatile boolean wantRtc = false;        // 06/12a: xin máy chủ bật đường UDP WebRTC (HELLO rtc:1)
    private volatile RtcBridge rtcBridge;            // 06/12a: cầu nối RtcLink (null = chạy TCP như cũ)
    private final java.util.concurrent.atomic.AtomicInteger rtcFrames = new java.util.concurrent.atomic.AtomicInteger();
    private final java.util.concurrent.atomic.AtomicLong rtcBytes = new java.util.concurrent.atomic.AtomicLong();
    private volatile boolean closed = false;
    private volatile boolean parked = false;         // 04/12d · phiên đang đậu trong StreamPool: tuyệt đối không tự nối lại
    private volatile JSONObject lastEp, lastWelcome; // 04/12d · nhớ thông tin phiên gần nhất để phát lại khi nhận lại phiên đậu
    private volatile boolean lastDirect = false;
    private volatile int lastW = 0, lastH = 0;
    private volatile Session cur;
    private volatile Socket dialing;               // socket đang nối dở (close() đóng luôn cho nhanh)
    private volatile long lastKeyReq = 0;
    private volatile boolean preview = false;      // ô xem trước: hình nhỏ, chỉ xem (xem preview())
    private volatile int previewMax = 480;
    // 18/11 · ô điều khiển trong màn "nhiều máy" (xem tile()): giới hạn riêng của phiên — 0 = theo mức chất lượng
    private volatile int tileMaxh = 0, tileFps = 0, tileKbps = 0;
    /** 06/12j: tần số màn hình điện thoại khách (60 / 90 / 120 Hz) — ControlActivity đặt lúc mở. Số khung xin máy chủ khi không phải ô nhỏ
     *  (trước cố định 60): máy chủ lấy số nhỏ nhất giữa số này, FPS máy (máy thật = màn máy) và bậc mạng. */
    static volatile int uiHz = 60;
    private volatile boolean limitPending = false;       // limit() gọi lúc chưa vào phiên → gửi ngay sau WELCOME
    private Thread net;
    // chỉ luồng mạng dùng
    private String node = "";
    private boolean hadVideo = false;
    private int pcOffTries = 0;

    public StreamClient(Context c, String phoneId, String quality, Listener listener) {
        app = c.getApplicationContext();
        prefs = app.getSharedPreferences("stream", Context.MODE_PRIVATE);
        phone = phoneId;
        q = quality == null || quality.isEmpty() ? "auto" : quality;
        ui = listener;
    }

    public void setVideoSink(VideoSink s) { sink = s; }
    /** 05/12c · H: gắn bộ phát âm thanh và bật cờ HELLO "audio":1 (gọi trước start()). */
    public void setAudioSink(AudioSink s) {
        audioSink = s;
        JSONObject j = lastAudioInfo;
        if (s != null && j != null && !closed) s.onAudioInfo(j);
    }
    public StreamClient setAudio(boolean v) { wantAudio = v; return this; }
    /** 05/12c · H: báo máy chủ bật (true) / tắt gửi tiếng (false) — máy chủ vẫn giữ bắt tiếng để loa máy im. */
    public void audioCtl(boolean on) { if (!pc) send(C_AUDIO_CTL, new byte[]{(byte) (on ? 1 : 0)}); }

    /** 06/12a: bật cờ HELLO "rtc":1 (chỉ dùng cho màn điều khiển 1 máy Android khi WebRTC sẵn sàng). */
    public StreamClient setRtc(boolean v) { wantRtc = v; return this; }
    /** 06/12a: gắn / tháo cầu nối RtcLink. */
    public void setRtcBridge(RtcBridge b) { rtcBridge = b; }
    /** 06/12a: gửi tin báo hiệu C_RTC (0x1E, JSON UTF-8) — luôn đi trên đường TCP / WebSocket. */
    public boolean sendRtc(JSONObject body) {
        if (body == null) return false;
        return send(C_RTC, body.toString().getBytes(StandardCharsets.UTF_8));
    }
    /** 06/12a: xin khung khoá ngay (bỏ chờ 1 giây) — dùng khi vừa từ UDP lùi về TCP. */
    public void requestKeyframeNow() {
        lastKeyReq = 0;
        requestKeyframe();
    }
    /** 06/12a: RtcLink báo vừa nhận 1 khung UDP (tính FPS + đánh dấu phiên đã có hình). */
    public void noteRtcFrame() {
        rtcFrames.incrementAndGet();
        hadVideo = true;
    }
    /** 06/12a: RtcLink cộng số byte nhận qua UDP trong 1 giây qua (tính kbps cho onStats). */
    public void noteRtcBytes(long delta) {
        if (delta > 0) rtcBytes.addAndGet(delta);
    }
    /** 06/12b: báo luồng ghi BRS-tx vừa từ UDP về TCP / đỗ nền / đóng → xả TOUCH_CANCEL & KEY_UP qua TCP nếu còn giữ trên DC. */
    public void onRtcFallbackToTcp() {
        Session s = cur;
        if (s == null || s.dead || closed) return;
        synchronized (s.lock) {
            s.rtcFallback = true;
            s.lock.notifyAll();
        }
    }
    /** 06/12a: xoá ACK TCP đang chờ khi vừa chuyển sang UDP. */
    public void clearPendingAck() {
        Session s = cur;
        if (s == null) return;
        synchronized (s.lock) {
            s.ptsNew = false;
            s.ackNow = false;
        }
    }
    /** 06/12a: thời điểm (uptimeMillis) nhận khung S_VIDEO TCP gần nhất trong phiên hiện tại. */
    public long lastTcpVideoAt() {
        Session s = cur;
        return s == null ? 0L : s.lastTcpVid;
    }
    /** 06/12a: S_STATS gần nhất từ máy chủ + thời điểm (uptimeMillis) nhận được. */
    public JSONObject lastServerStats() {
        Session s = cur;
        return s == null ? null : s.server;
    }
    public long lastServerStatsAt() {
        Session s = cur;
        return s == null ? 0L : s.serverAt;
    }

    /** 04/12d · Đổi nơi nhận sự kiện (khi đậu vào StreamPool hoặc nhận lại vào ControlActivity). */
    public void setListener(Listener listener) { ui = listener; }

    /** 04/12d · Đánh dấu phiên đang đậu (giữ kết nối nền): mất mạng / lỗi sẽ kết thúc im lặng, KHÔNG tự nối lại. */
    public void setParked(boolean v) {
        parked = v;
        if (!v) lastKeyReq = 0;                      // nhận lại phiên → cho phép xin khung khoá ngay
    }

    public boolean isParked() { return parked; }
    public String phoneId() { return phone; }
    public String quality() { return q; }

    private boolean rs;                                        // 12/12i · #124: vừa đổi độ phân giải máy → HELLO rs=1 (máy chủ đọc lại cỡ màn hình)
    public void setRs(boolean v) { rs = v; }

    /** 12/12i · #124: Nét 2K của điện thoại gửi dạng {q:"hd", uhd:2} — máy chủ 12/12i = 2K, 12/12h = Siêu nét, cũ hơn = Nét. Máy PC gửi nguyên. */
    private JSONObject putQ(JSONObject o, String v) throws org.json.JSONException {
        return "2k".equals(v) && !pc ? o.put("q", "hd").put("uhd", 2) : o.put("q", v);
    }
    public JSONObject lastEndpoint() { return lastEp; }
    public JSONObject lastWelcome() { return lastWelcome; }
    public boolean lastDirect() { return lastDirect; }
    public int lastWidth() { return lastW; }
    public int lastHeight() { return lastH; }

    /** Chế độ ô xem trước (danh sách máy / "Xem tất cả"): hình nhỏ (cạnh dài ≤ maxh, 160–480), ~8 khung/giây, chỉ xem — không đá
     *  phiên điều khiển đang mở, không bị phiên điều khiển đá. Gọi trước start(). Máy chủ chưa hỗ trợ → onStopped("NO_PREVIEW"). */
    public StreamClient preview(int maxh) {
        preview = true;
        previewMax = Math.max(160, Math.min(480, maxh));
        return this;
    }

    /** 18/11 · Ô điều khiển trong màn "NHIỀU MÁY": vẫn là phiên ĐIỀU KHIỂN bình thường (chạm, phím, chữ đầy đủ — máy chủ kiểm quyền
     *  từng máy như mọi phiên) nhưng xin hình nhẹ hơn mức chất lượng: cạnh dài ≤ maxh (≥ 320), tối đa fps khung/giây (10–60),
     *  trần kbps (≥ 300) — số nào = 0 là "theo mức chất lượng". Nhiều ô nhỏ cùng lúc → đỡ tốn mạng của khách, đỡ nặng máy chủ.
     *  Chỉ dùng các trường máy chủ đã có sẵn (HELLO maxh / fps · QUALITY fps / kbps); máy chủ cũ bỏ qua trường lạ. Gọi trước start(). */
    public StreamClient tile(int maxh, int fps, int kbps) {
        tileMaxh = maxh <= 0 ? 0 : Math.max(320, maxh);
        tileFps = fps <= 0 ? 0 : Math.max(10, Math.min(60, fps));
        tileKbps = kbps <= 0 ? 0 : Math.max(300, Math.min(20000, kbps));
        return this;
    }

    /** 18/11 · Đổi giới hạn khung/giây + trần kbps LÚC ĐANG CHẠY (ô vừa khuất → nhẹ hẳn; hiện lại → như cũ), nhớ cho lần nối lại.
     *  0 = theo mức chất lượng. Cạnh dài (maxh) chỉ đổi được khi mở phiên mới. */
    public void limit(int fps, int kbps) {
        tileFps = fps <= 0 ? 0 : Math.max(10, Math.min(60, fps));
        tileKbps = kbps <= 0 ? 0 : Math.max(300, Math.min(20000, kbps));
        limitPending = true;                             // chưa vào phiên (đang nối) → luồng mạng gửi ngay sau WELCOME
        if (sendLimit()) limitPending = false;
    }

    /** QUALITY kèm fps + kbps. Luôn gửi fps rõ ràng (0 → 60: máy chủ tự lấy số nhỏ hơn giữa 60 và mức chất lượng) vì máy chủ giữ
     *  số fps cũ khi tin không có; có "fps" + không đổi mức → máy chủ coi là app tự chỉnh, không xoá mức mạng đã dò. */
    private boolean sendLimit() {
        try {
            return send(C_QUALITY, putQ(new JSONObject(), q).put("fps", tileFps > 0 ? tileFps : Math.max(60, Math.min(120, uiHz))).put("kbps", tileKbps)
                    .toString().getBytes(StandardCharsets.UTF_8));
        } catch (Exception e) { return false; }
    }

    public void start() {
        if (net != null || closed) return;
        net = new Thread(this::run, "BRS-net");
        net.start();
    }

    /** Đã vào phiên (nhận WELCOME) → gửi lệnh được. */
    public boolean isLive() {
        Session s = cur;
        return s != null && s.ready && !s.dead && !closed;
    }

    /** 16/11: đã bao lâu (ms) không nhận được gì từ máy chủ trong phiên đang mở · −1 = chưa vào phiên.
     *  Máy chủ gửi ít nhất 1 tin / giây → quá ~2,5 giây im lặng = mạng của khách đang nghẽn (màn điều khiển báo "mạng chậm — đang chờ hình"). */
    public long silentMs() {
        Session s = cur;
        return s == null || !s.ready || s.dead || closed ? -1 : SystemClock.uptimeMillis() - s.lastRx;
    }

    /** Đóng hẳn: gửi BYE rồi cắt kết nối (làm ở luồng nền, gọi từ luồng giao diện được). */
    public void close() {
        if (closed) return;
        closed = true;
        final Session s = cur;
        final Socket d = dialing;
        if (s != null) synchronized (s.lock) { s.rtcFallback = true; s.bye = true; s.lock.notifyAll(); }
        Thread t = net;
        if (t != null) t.interrupt();
        new Thread(() -> {
            if (s != null) { try { Thread.sleep(400); } catch (InterruptedException ignored) { } }
            kill(s);                                   // luồng ghi chưa kịp gửi BYE (mạng nghẽn) → cắt luôn
            closeQuietly(d);
        }, "BRS-close").start();
    }

    // ================================================================ lệnh gửi máy (gọi từ luồng nào cũng được)

    /** Chạm: nx, ny = 0..1 trên khung hình đã giải mã; pointer 0–9. Lệnh kéo được gộp: tối đa 1 lệnh / ngón / 8 ms. */
    public void touch(int action, int pointer, float nx, float ny) {
        if (pointer < 0 || pointer > 9) return;
        Session s = cur;
        if (s == null || !s.ready || s.dead || closed) return;
        int x = u16(nx), y = u16(ny);
        synchronized (s.lock) {
            if (action == TOUCH_MOVE) {
                Move m = s.moving[pointer];
                if (m != null) { m.x = x; m.y = y; return; }          // lệnh kéo chưa gửi → chỉ cập nhật toạ độ mới nhất
                m = new Move(pointer, x, y);
                s.moving[pointer] = m;
                s.q.addLast(m);
            } else {
                s.moving[pointer] = null;                              // lệnh kéo đang chờ giữ nguyên toạ độ, đi trước lệnh này
                s.q.addLast(new Out(C_TOUCH, touchBytes(action, pointer, x, y)));
            }
            s.lock.notifyAll();
        }
    }

    /** Phím Android: action 0 nhấn · 1 nhả; meta = trạng thái Shift/Ctrl… của Android. */
    public void key(int action, int code, int meta) {
        send(C_KEY, keyBytes(action, code, meta));
    }

    /** Nhấn + nhả 1 phím. */
    public void press(int code, int meta) { key(KEY_DOWN, code, meta); key(KEY_UP, code, meta); }

    /** Gõ chữ (máy chủ tự chia chữ dài). */
    public void text(String t) {
        if (t != null && !t.isEmpty()) send(C_TEXT, t.getBytes(StandardCharsets.UTF_8));
    }

    /** 21/11f · Chuột thật (máy PC — kiểu "Bàn di chuột"): action 0 rê · 1 nhấn · 2 nhả; button 0 trái · 1 phải · 2 giữa; nx, ny = 0..1. */
    public void mouse(int action, int button, float nx, float ny) {
        int x = u16(nx), y = u16(ny);
        send(C_MOUSE, new byte[]{(byte) action, (byte) button, (byte) (x >>> 8), (byte) x, (byte) (y >>> 8), (byte) y});
    }

    /** Lăn chuột: h, v theo nấc 120; v > 0 = lăn lên. */
    public void scroll(float nx, float ny, int h, int v) {
        int x = u16(nx), y = u16(ny), hh = Math.max(-32768, Math.min(32767, h)), vv = Math.max(-32768, Math.min(32767, v));
        send(C_SCROLL, new byte[]{(byte) (x >>> 8), (byte) x, (byte) (y >>> 8), (byte) y, (byte) (hh >>> 8), (byte) hh, (byte) (vv >>> 8), (byte) vv});
    }

    /** Lệnh hệ thống: back · home · recents · power · volup · voldown · rotate · notif · menu. */
    public void cmd(String name) {
        try { send(C_CMD, new JSONObject().put("cmd", name).toString().getBytes(StandardCharsets.UTF_8)); } catch (Exception ignored) { }
    }

    /** 12/12c · #112: xin máy chủ báo ô nhập chữ trong máy (S_IME) — chỉ máy chủ có WELCOME "ime": 1 mới hiểu (máy chủ cũ bỏ qua). */
    public void imeWatch(boolean on) {
        try { send(C_CMD, new JSONObject().put("cmd", "imewatch").put("on", on ? 1 : 0).toString().getBytes(StandardCharsets.UTF_8)); } catch (Exception ignored) { }
    }

    /** Xoay máy: "land" (khoá ngang) · "port" (khoá dọc). Máy chủ cũ chỉ hiểu "rotate" (đổi qua lại) — vẫn chạy. */
    public void rotate(String to) {
        try { send(C_CMD, new JSONObject().put("cmd", "rotate").put("to", to).toString().getBytes(StandardCharsets.UTF_8)); } catch (Exception ignored) { }
    }

    /** Đổi chất lượng: eco · bal · hd · auto (nhớ luôn cho lần nối lại). */
    /** 21.11k · máy PC: đổi mức nét + khung hình/giây khách chọn (0 = theo mức nét). */
    public void quality(String nq, int fx) {
        if (nq == null || nq.isEmpty()) return;
        q = nq; fpsx = Math.max(0, Math.min(120, fx));
        try { send(C_QUALITY, new JSONObject().put("q", nq).put("fpsx", fpsx).toString().getBytes(StandardCharsets.UTF_8)); } catch (Exception ignored) { }
    }

    public void quality(String nq) {
        if (nq == null || nq.isEmpty()) return;
        q = nq;
        try { send(C_QUALITY, putQ(new JSONObject(), nq).toString().getBytes(StandardCharsets.UTF_8)); } catch (Exception ignored) { }
    }

    /** Đặt bộ nhớ copy của máy ảo; paste = dán luôn vào ô đang nhập. */
    public void clipSet(String text, boolean paste) {
        if (text == null) return;
        byte[] t = text.getBytes(StandardCharsets.UTF_8);
        byte[] p = new byte[t.length + 1];
        p[0] = (byte) (paste ? 1 : 0);
        System.arraycopy(t, 0, p, 1, t.length);
        send(C_CLIP, p);
    }

    /** Xin khung khoá mới (bộ giải mã lỗi / vừa có Surface mới). Tối đa 1 lần / giây. */
    public boolean sendMacro(JSONObject body) {
        if (body == null) return false;
        return send(C_MACRO, body.toString().getBytes(StandardCharsets.UTF_8));
    }

    public void requestKeyframe() {
        long now = SystemClock.uptimeMillis();
        if (now - lastKeyReq < 1000) return;
        if (send(C_KEYFRAME, null)) lastKeyReq = now;
    }

    private boolean send(int type, byte[] p) {
        Session s = cur;
        if (s == null || !s.ready || s.dead || closed) return false;
        synchronized (s.lock) {
            if (s.q.size() > 3000) return false;
            s.q.addLast(new Out(type, p));
            s.lock.notifyAll();
        }
        return true;
    }

    // ================================================================ vòng nối / nối lại (luồng BRS-net)

    private void run() {
        try { android.os.Process.setThreadPriority(prio()); } catch (Throwable ignored) { }
        final long[] bo = preview ? BACKOFF_PREVIEW : BACKOFF;
        JSONObject ep = null;
        boolean refetch = true, authRetried = false;
        int attempt = 0;
        String why = "";
        while (!closed) {
            if (parked) { stop("PARKED_LOST", ""); break; }          // 04/12d · phiên đang đậu không bao giờ tự nối lại
            final int a = attempt;
            final String w = why;
            post(l -> l.onConnecting(a, w));
            long delay = bo[Math.min(attempt, bo.length - 1)];
            boolean opened = false;
            hadVideo = false;
            try {
                if (ep == null || refetch) {
                    ep = endpoint();
                    refetch = false;
                    lastEp = ep;
                    final JSONObject e = ep;
                    post(l -> l.onEndpoint(e));
                }
                String token = token();
                Session s = open(ep);
                opened = true;
                session(s, token);
                if (parked) { stop("PARKED_LOST", ""); break; }      // 04/12d · đứt lúc đang đậu → bỏ khỏi bể, không nối lại
                why = Ui.L("Mất kết nối với máy chủ.", "Lost connection to the server.");
            } catch (Stop e) {
                if (parked) { stop(e.code, e.msg); break; }          // 04/12d · bị đá (KICKED) / lỗi hẳn lúc đang đậu → xoá im lặng
                if (!"AUTH".equals(e.code) || authRetried) { stop(e.code, e.msg); break; }
                authRetried = true;                                    // mã đăng nhập hết hạn → làm mới 1 lần rồi nối lại ngay
                boolean fresh = false;
                try {
                    Api.expiresAt = 0;
                    Api.token();
                    fresh = true;
                } catch (Exception t) {
                    if (!Api.loggedIn()) { stop("LOGIN", Api.friendly(t)); break; }   // refresh token bị từ chối → đăng nhập lại
                    why = Api.friendly(t);                                         // chỉ là lỗi mạng → thử lại sau
                }
                if (fresh) { why = ""; continue; }
            } catch (Retry e) {
                if (parked) { stop("PARKED_LOST", ""); break; }      // 04/12d · lỗi tạm lúc đang đậu → không thử lại
                if (e.refetch) refetch = true;
                if (e.delay > 0) delay = preview ? Math.max(delay, e.delay) : e.delay;
                why = e.msg;
                final String c = e.code, m = e.msg;
                final JSONObject x = e.extra;
                post(l -> l.onProblemX(c, m, x));
            } catch (Exception e) {
                if (closed) break;
                if (parked) { stop("PARKED_LOST", ""); break; }      // 04/12d · mất mạng lúc đang đậu → không nối lại
                if (!opened) refetch = true;                          // không nối được đường nào → lần sau hỏi lại máy chủ
                why = opened ? Ui.L("Mất kết nối với máy chủ.", "Lost connection to the server.")
                        : Ui.L("Không nối được máy chủ phát hình — kiểm tra mạng.", "Can't reach the stream server — check your network.");
            }
            if (closed) break;
            if (parked) { stop("PARKED_LOST", ""); break; }
            if (hadVideo) { attempt = 0; authRetried = false; delay = bo[0]; }
            try { Thread.sleep(delay); } catch (InterruptedException ie) { if (closed) break; }
            attempt++;
        }
    }

    private void stop(String code, String msg) {
        post(l -> l.onStopped(code, msg));
    }

    /** Ô xem trước chạy nền (nhường giao diện + phiên điều khiển); phiên điều khiển ưu tiên như luồng vẽ. */
    private int prio() {
        return preview ? android.os.Process.THREAD_PRIORITY_BACKGROUND : android.os.Process.THREAD_PRIORITY_DISPLAY;
    }

    private String token() throws Exception {
        try { return Api.token(); }
        catch (Api.ApiError e) {
            if (e.status == 401) throw new Stop("LOGIN", Api.friendly(e));
            throw e;
        }
    }

    /** Hỏi máy này đang nằm ở máy chủ nào + cách nối (RPC cloudphone_endpoint). */
    private JSONObject endpoint() throws Exception {
        for (int t = 0; ; t++) {
            try {
                Object o = Api.rpc(pc ? "pc_endpoint" : "cloudphone_endpoint", new JSONObject().put("p_id", phone));
                if (o instanceof JSONObject) return (JSONObject) o;
                throw new Stop("NOT_FOUND", Ui.L("Không tìm thấy máy.", "Phone not found."));
            } catch (Api.ApiError e) {
                String m = String.valueOf(e.getMessage());
                if (m.contains("NOT_LOGGED_IN") || m.contains("SESSION_EXPIRED")) throw new Stop("LOGIN", Api.friendly(e));
                if (m.contains("NOT_FOUND")) throw new Stop("NOT_FOUND", Ui.L("Không tìm thấy máy.", "Phone not found."));
                if (m.contains("NOT_ALLOWED")) throw new Stop("NOT_ALLOWED", Ui.L("Bạn không có quyền mở máy này.", "You are not allowed to open this phone."));
                if (e.status == 401 && t == 0) { Api.expiresAt = 0; continue; }          // mã truy cập hết hạn → làm mới rồi hỏi lại
                if (e.status == 404 && pc && m.contains("pc_endpoint"))
                    throw new Stop("NO_RPC", Ui.L("Hệ thống chưa bật điều khiển máy PC — báo shop cập nhật cơ sở dữ liệu (v43).", "PC remote control isn't enabled on the server yet."));
                if (e.status == 404 && m.contains("cloudphone_endpoint"))
                    throw new Stop("NO_RPC", Ui.L("Máy chủ chưa cập nhật giao thức phát hình mới.", "The server hasn't been updated for the new stream yet."));
                throw new Retry("NET", Ui.L("Không lấy được thông tin máy chủ: ", "Couldn't get server info: ") + Api.friendly(e), true, 0);
            }
        }
    }

    /** Nối SO LE (xem race): LAN trực tiếp (400 ms) → IP công khai / VPS trong nước (2 s) → WebSocket (8 s), cách nhau 0,5 giây; đường nối được lần trước thử đầu tiên. */
    private Session open(JSONObject ep) throws Exception {
        String st = str(ep, "status");
        if (pc) {                                   // máy PC: "status" là trạng thái trong kho (Đang thuê / Sẵn sàng…), máy chưa nối tới trạm → chờ lùi dần
            if (!ep.optBoolean("online", false)) {
                pcOffTries++;
                long wait = pcOffTries <= 3 ? 1500L : pcOffTries <= 6 ? 3000L : 5000L;
                throw new Retry("OFFLINE", Ui.L("Máy PC chưa sẵn sàng (đang tắt, đang khởi động hoặc đang cài Windows)", "The PC isn't ready yet (off, starting or installing Windows)"), true, wait);
            }
            pcOffTries = 0;
            st = "";
        }
        if (!st.isEmpty() && !"active".equals(st))
            throw new Stop("NOT_ACTIVE", Ui.L("Máy chưa chạy (đang tạo, tạm dừng hoặc đã hết hạn).", "This phone is not running."));
        node = str(ep, "node");
        JSONObject stream = ep.optJSONObject("stream");
        String cert = str(stream, "cert").trim();
        List<Path> paths = paths(stream, cert);
        if (!ep.optBoolean("online", false) || paths.isEmpty())
            throw new Retry("OFFLINE", Ui.L("Máy chủ đang bảo trì / offline", "Server under maintenance / offline"), true, 10000);
        if (preview && !truthy(stream.opt("preview")))                // máy chủ cũ: phiên xem trước sẽ đá phiên điều khiển → không mở
            throw new Stop("NO_PREVIEW", Ui.L("Máy chủ chưa hỗ trợ xem trước.", "This server has no live preview yet."));
        return race(paths, cert);
    }

    /** 05/12: nối SO LE như web (play.html RACE_GAP) — trước đây thử LẦN LƯỢT (LAN 0,4 s → IP công khai 2 s → Cloudflare 8 s): máy chủ
     *  không mở cổng ra ngoài thì lần vào máy đầu tiên (mỗi 6 giờ / mỗi loại mạng) chờ thêm 2–4 giây, web thì vào ngay. Nay: mở đường đầu,
     *  cứ 0,5 giây chưa xong thì mở thêm đường kế (các đường trước đều hỏng thì mở ngay) — đường nào nối xong trước thắng, đường thua
     *  tự đóng. Chưa gửi HELLO nên đường thua không đá phiên nào. */
    private static final long RACE_GAP_MS = 500;

    /** 06/12h: số "ping" hiện cho khách. Hình + chạm đang đi UDP → RTT thật của đường UDP (cặp ICE), không phải ping TCP: 4G/5G nhà mạng
     *  hay giữ gói TCP nhỏ → ping TCP 200–300 ms trong khi UDP chỉ ~40 ms (ảnh khách 06/12 18:35: 281 ms đỏ mà UDP 41 ms) → khách tưởng lag. */
    private int uiPing(Session s) {
        RtcBridge rb = rtcBridge;
        if (rb != null && rb.isRtcOn()) {
            int r = rb.rtcRttMs();
            if (r >= 0) return r;
        }
        return s.ping;
    }

    private Session race(final List<Path> paths, final String cert) throws Exception {
        final Object lk = new Object();
        final Session[] win = {null};
        final Path[] winP = {null};
        final int[] done = {0};
        final boolean[] dfail = {false};
        final Exception[] last = {null};
        int started = 0;
        for (int i = 0; i < paths.size(); i++) {
            if (closed) throw new IOException("closed");
            final Path p = paths.get(i);
            Thread t = new Thread(() -> {
                Session got = null;
                Exception err = null;
                try { got = p.ws ? dialWs(p) : dialDirect(p, cert); } catch (Exception e) { err = e; }
                boolean won = false;
                synchronized (lk) {
                    done[0]++;
                    if (got != null && win[0] == null && !closed) { win[0] = got; winP[0] = p; won = true; }
                    else if (err != null) { last[0] = err; if (!p.ws && p.timeout > 400) dfail[0] = true; }   // 20/12a: IP LAN (400 ms) ở ngoài nhà luôn hỏng → không tính
                    lk.notifyAll();
                }
                if (got != null && !won) kill(got);                     // đường thua / đã đóng → cắt ngay
            }, "BRS-dial");
            t.setDaemon(true);
            t.start();
            started++;
            if (i == paths.size() - 1) break;
            long end = System.currentTimeMillis() + RACE_GAP_MS;
            synchronized (lk) {
                while (win[0] == null && done[0] < started && !closed) {
                    long left = end - System.currentTimeMillis();
                    if (left <= 0) break;
                    lk.wait(left);
                }
                if (win[0] != null) break;
            }
        }
        Session s;
        boolean wsAfterFail;
        Exception e;
        synchronized (lk) {
            while (win[0] == null && done[0] < started && !closed) lk.wait(250);
            s = win[0];
            wsAfterFail = s != null && winP[0].ws && dfail[0];
            e = last[0];
        }
        if (s != null) {
            if (wsAfterFail) {                      // đường trực tiếp vừa hỏng → 10 phút tới đi đường vừa vào được trước (20/12a: trước là 6 GIỜ)
                try { prefs.edit().putLong(failKey(), System.currentTimeMillis()).apply(); } catch (Exception ignored) { }
            }
            return s;
        }
        if (closed) throw new IOException("closed");
        if (e instanceof IOException) throw (IOException) e;
        throw new IOException(e == null ? "no path" : String.valueOf(e.getMessage()), e);
    }

    private List<Path> paths(JSONObject st, String cert) {
        List<Path> out = new ArrayList<>();
        if (st == null) return out;
        JSONArray d = st.optJSONArray("direct");
        boolean isCell = "c".equals(netTag());
        if (!cert.isEmpty() && d != null) {                           // không có mã chứng chỉ → bỏ đường trực tiếp
            for (int pass = 0; pass < 2; pass++) {
                if (isCell && pass == 0) continue;                    // 14/12b: 4G/5G bỏ qua IP LAN 192.168.x.x (đỡ tốn 400 ms chờ vô ích mỗi lần mở)
                for (int i = 0; i < d.length(); i++) {
                    JSONObject e = d.optJSONObject(i);
                    if (e == null) continue;
                    boolean lan = e.optBoolean("lan", false);
                    if (lan != (pass == 0)) continue;
                    String host = str(e, "host").trim();
                    int port = e.optInt("port", 0);
                    if (host.isEmpty() || port <= 0 || port > 65535) continue;
                    out.add(new Path(false, host, port, lan ? 400 : 2000, "d:" + host + ":" + port));
                }
            }
        }
        String wss = str(st, "wss").trim();                           // 14/12b: đường WSS qua VPS Việt Nam (r1.cloudblue.vn ~25 ms) ưu tiên trước Cloudflare
        if (wss.startsWith("wss://") || wss.startsWith("ws://")) out.add(new Path(true, wss, 0, 5000, "wss"));
        String ws = str(st, "ws").trim();
        if ((ws.startsWith("wss://") || ws.startsWith("ws://")) && !ws.equals(wss)) out.add(new Path(true, ws, 0, 8000, "ws"));
        String last = prefs.getString(pathKey(), "");
        // Cloudflare (ws) chỉ được đưa lên đầu khi đường trực tiếp đã hỏng trong 10 phút qua (cùng máy chủ + loại mạng).
        // 20/12a · #3: trước là 6 giờ → máy chủ khởi động lại 1 lần là cả buổi đi đường vòng ~50 ms dù đường nhanh chỉ ~18 ms.
        // Trước đây app nhớ Cloudflare mãi mãi → modem mở cổng rồi vẫn đi đường vòng (trễ ~100 ms, giật).
        long age = System.currentTimeMillis() - prefs.getLong(failKey(), 0L);
        boolean wsFirst = age >= 0 && age < 600_000L;
        if (last.startsWith("d:") || (("ws".equals(last) || "wss".equals(last)) && wsFirst)) {
            for (int i = 1; i < out.size(); i++) {
                if (out.get(i).key.equals(last)) { out.add(0, out.remove(i)); break; }
            }
        }
        return out;
    }

    /** Nhớ đường nối được theo máy chủ + loại mạng (wifi / di động): ở nhà dùng LAN, ra ngoài dùng đường đã chạy được. */
    private String pathKey() { return "path_" + node + "_" + netTag(); }

    /** Lúc đường trực tiếp hỏng gần nhất (theo máy chủ + loại mạng). */
    private String failKey() { return "dfail_" + node + "_" + netTag(); }

    private String netTag() { return netTag(app); }

    /** 16/11 · mạng yếu: tốc độ tải xuống (kbps) Android ước lượng cho mạng đang dùng — CHỈ gửi khi thấp (< 2500) để máy chủ bắt đầu ở mức
     *  nhẹ ngay từ đầu (khỏi phát nét cao rồi mới hạ → đứng hình mấy giây đầu). 0 = không rõ / mạng khoẻ (máy chủ tự đo như cũ). */
    private int downKbps() {
        try {
            ConnectivityManager cm = (ConnectivityManager) app.getSystemService(Context.CONNECTIVITY_SERVICE);
            Network n = cm == null ? null : cm.getActiveNetwork();
            NetworkCapabilities nc = n == null ? null : cm.getNetworkCapabilities(n);
            int k = nc == null ? 0 : nc.getLinkDownstreamBandwidthKbps();
            return k >= 60 && k < 2500 ? k : 0;
        } catch (Exception e) { return 0; }
    }

    /** Loại mạng đang dùng: w = wifi / dây · c = 4G/5G · x = không rõ. */
    static String netTag(Context app) {
        try {
            ConnectivityManager cm = (ConnectivityManager) app.getSystemService(Context.CONNECTIVITY_SERVICE);
            if (cm == null) return "x";
            Network n = cm.getActiveNetwork();
            NetworkCapabilities nc = n == null ? null : cm.getNetworkCapabilities(n);
            if (nc == null) return "x";
            if (nc.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) || nc.hasTransport(NetworkCapabilities.TRANSPORT_ETHERNET)) return "w";
            if (nc.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR)) return "c";
            return "x";
        } catch (Exception e) { return "x"; }
    }

    // ---- đường trực tiếp: TCP + TLS, kiểm SHA-256 của chứng chỉ máy chủ (không kiểm CA / tên máy) ----
    private Session dialDirect(Path p, String cert) throws Exception {
        Socket raw = new Socket();
        dialing = raw;
        try {
            try { raw.setReceiveBufferSize(1 << 20); } catch (Exception ignored) { }
            try { raw.setTrafficClass(0xB8); } catch (Exception ignored) { }
            raw.connect(new InetSocketAddress(p.host, p.port), p.timeout);
            if (closed) throw new IOException("closed");
            raw.setTcpNoDelay(true);
            raw.setSoTimeout(Math.max(3000, p.timeout * 2));               // chờ bắt tay TLS
            SSLContext ctx = SSLContext.getInstance("TLS");
            ctx.init(null, new TrustManager[]{new Pin(cert)}, null);
            SSLSocket ss = (SSLSocket) ctx.getSocketFactory().createSocket(raw, p.host, p.port, true);
            ss.startHandshake();                                            // sai chứng chỉ → CertificateException → thử đường sau
            raw.setSoTimeout(DEAD_MS);
            ss.setSoTimeout(DEAD_MS);
            return new Session(raw, ss, new BufferedInputStream(ss.getInputStream(), 65536), ss.getOutputStream(), false, p.key);
        } catch (Exception e) {
            closeQuietly(raw);
            throw e;
        } finally {
            dialing = null;
        }
    }

    /** Chỉ chấp nhận đúng chứng chỉ có SHA-256 (DER) = stream.cert. */
    private static final class Pin implements X509TrustManager {
        private final String want;
        Pin(String hex) { want = hex.trim().toLowerCase(Locale.ROOT).replace(":", ""); }

        @Override public void checkClientTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            throw new CertificateException("client certificates not supported");
        }

        @Override public void checkServerTrusted(X509Certificate[] chain, String authType) throws CertificateException {
            if (chain == null || chain.length == 0) throw new CertificateException("no server certificate");
            byte[] d;
            try { d = MessageDigest.getInstance("SHA-256").digest(chain[0].getEncoded()); }
            catch (NoSuchAlgorithmException e) { throw new CertificateException(e); }
            if (want.isEmpty() || !hex(d).equals(want)) throw new CertificateException("server certificate does not match stream.cert");
        }

        @Override public X509Certificate[] getAcceptedIssuers() { return new X509Certificate[0]; }
    }

    // ---- WebSocket (RFC 6455) qua Cloudflare: kiểm chứng chỉ bình thường (CA + tên miền) ----
    private Session dialWs(Path p) throws Exception {
        URI u = new URI(p.host);
        String scheme = u.getScheme() == null ? "wss" : u.getScheme().toLowerCase(Locale.ROOT);
        boolean tls = !"ws".equals(scheme);
        String host = u.getHost();
        if (host == null || host.isEmpty()) throw new IOException("bad ws url");
        int port = u.getPort() > 0 ? u.getPort() : (tls ? 443 : 80);
        String path = u.getRawPath() == null || u.getRawPath().isEmpty() ? "/" : u.getRawPath();
        if (u.getRawQuery() != null) path += "?" + u.getRawQuery();
        Socket raw = new Socket();
        dialing = raw;
        try {
            try { raw.setTrafficClass(0xB8); } catch (Exception ignored) { }
            raw.connect(new InetSocketAddress(host, port), p.timeout);
            if (closed) throw new IOException("closed");
            raw.setTcpNoDelay(true);
            raw.setSoTimeout(p.timeout);
            Socket sock = raw;
            if (tls) {
                SSLSocketFactory f = (SSLSocketFactory) SSLSocketFactory.getDefault();
                SSLSocket ss = (SSLSocket) f.createSocket(raw, host, port, true);
                try {                                                   // SNI (Cloudflare cần) — hầu hết máy tự gửi, đặt thêm cho chắc
                    SSLParameters sp = ss.getSSLParameters();
                    List<SNIServerName> names = new ArrayList<>();
                    names.add(new SNIHostName(host));
                    sp.setServerNames(names);
                    ss.setSSLParameters(sp);
                } catch (Exception ignored) { }
                ss.startHandshake();
                if (!HttpsURLConnection.getDefaultHostnameVerifier().verify(host, ss.getSession()))
                    throw new SSLPeerUnverifiedException("certificate does not match " + host);
                ss.setSoTimeout(p.timeout);
                sock = ss;
            }
            InputStream in = new BufferedInputStream(sock.getInputStream(), 65536);
            OutputStream out = sock.getOutputStream();
            byte[] k = new byte[16];
            RND.nextBytes(k);
            String key = Base64.encodeToString(k, Base64.NO_WRAP);
            String hostHdr = port == (tls ? 443 : 80) ? host : host + ":" + port;
            String req = "GET " + path + " HTTP/1.1\r\n"
                    + "Host: " + hostHdr + "\r\n"
                    + "Upgrade: websocket\r\n"
                    + "Connection: Upgrade\r\n"
                    + "Sec-WebSocket-Key: " + key + "\r\n"
                    + "Sec-WebSocket-Version: 13\r\n"
                    + "User-Agent: BlueRobloxApp/" + Api.version + "\r\n\r\n";
            out.write(req.getBytes(StandardCharsets.ISO_8859_1));
            out.flush();
            String[] lines = readHead(in).split("\r\n");
            String[] status = lines.length > 0 ? lines[0].split(" ") : new String[0];
            if (status.length < 2 || !status[0].startsWith("HTTP/") || !"101".equals(status[1]))
                throw new IOException("WebSocket: " + (lines.length > 0 ? lines[0] : "?"));
            String accept = Base64.encodeToString(MessageDigest.getInstance("SHA-1")
                    .digest((key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").getBytes(StandardCharsets.ISO_8859_1)), Base64.NO_WRAP);
            boolean ok = false;
            for (int i = 1; i < lines.length; i++) {
                int c = lines[i].indexOf(':');
                if (c <= 0) continue;
                if ("sec-websocket-accept".equals(lines[i].substring(0, c).trim().toLowerCase(Locale.ROOT))
                        && accept.equals(lines[i].substring(c + 1).trim())) ok = true;
            }
            if (!ok) throw new IOException("WebSocket: bad Sec-WebSocket-Accept");
            raw.setSoTimeout(DEAD_MS);
            sock.setSoTimeout(DEAD_MS);
            return new Session(raw, sock, in, out, true, p.key);
        } catch (Exception e) {
            closeQuietly(raw);
            throw e;
        } finally {
            dialing = null;
        }
    }

    /** Đọc phần đầu HTTP tới dòng trống (đọc từng byte để không nuốt mất khung WebSocket phía sau). */
    private static String readHead(InputStream in) throws IOException {
        StringBuilder b = new StringBuilder(256);
        while (b.length() < 16384) {
            int c = in.read();
            if (c < 0) throw new EOFException("WebSocket: server closed the connection");
            b.append((char) c);
            int n = b.length();
            if (n >= 4 && b.charAt(n - 1) == '\n' && b.charAt(n - 2) == '\r' && b.charAt(n - 3) == '\n' && b.charAt(n - 4) == '\r')
                return b.substring(0, n - 4);
        }
        throw new IOException("WebSocket: response header too long");
    }

    // ================================================================ 1 phiên

    private void session(Session s, String token) throws Exception {
        cur = s;
        try {
            if (closed) return;
            JSONObject hello = new JSONObject().put("v", 2).put("token", token).put(pc ? "pc" : "phone", phone)
                    .put("client", "android").put("ver", Api.version)
                    .put("net", netTag());                       // w = wifi · c = 4G/5G → chế độ Tự động bắt đầu nhẹ hơn khi dùng 4G
            putQ(hello, q);                                      // 12/12i · #124: Nét 2K = {q:"hd", uhd:2}
            if (rs && !preview) hello.put("rs", 1);              // 12/12i · #124: vừa đổi độ phân giải máy (nối lại tự động cũng gửi — vô hại)
            if (preview) hello.put("mode", "preview").put("maxh", previewMax);
            else { int dl = downKbps(); if (dl > 0) hello.put("dl", dl); }   // 16/11: mạng yếu → gợi ý tốc độ (máy chủ cũ bỏ qua trường lạ)
            if (!preview && tileMaxh > 0) hello.put("maxh", tileMaxh);       // 18/11: ô "nhiều máy" — hình nhỏ hơn mức chất lượng
            if (!preview && tileFps > 0) hello.put("fps", tileFps);
            if (!preview && pc && fpsx > 0) hello.put("fpsx", fpsx);         // 21.11k: máy PC — FPS khách chọn (agent cũ bỏ qua)
            if (!preview && !pc && wantAudio) hello.put("audio", 1);         // 05/12c · H: app hỗ trợ nhận tiếng Opus
            if (!preview && !pc && tileMaxh == 0 && tileFps == 0 && tileKbps == 0 && wantRtc) hello.put("rtc", 1);   // 06/12a: đường hình UDP (WebRTC)
            rtcFrames.set(0);
            rtcBytes.set(0);
            writeMsg(s, C_HELLO, hello.toString().getBytes(StandardCharsets.UTF_8));
            s.lastRx = SystemClock.uptimeMillis();
            Thread tx = new Thread(() -> writer(s), "BRS-tx");
            tx.start();
            DataInputStream in = new DataInputStream(s.in);
            long statT = SystemClock.uptimeMillis();
            int frames = 0;
            long bytes = 0;
            while (!closed && !s.dead) {
                byte[] m;
                try { m = s.ws ? wsMessage(s, in) : directMessage(in); }
                catch (SocketTimeoutException te) { throw new IOException("no data for 6 s"); }
                long now = SystemClock.uptimeMillis();
                s.lastRx = now;
                if (m != null && m.length > 0) {
                    int type = m[0] & 0xFF;
                    if (type == S_VIDEO) {
                        RtcBridge rb = rtcBridge;
                        boolean onRtc = rb != null && rb.isRtcOn();          // 06/12a: hình đang đi UDP → bỏ khung TCP còn trên đường, không ACK
                        if (!onRtc && m.length > 10) {
                            s.lastTcpVid = now;
                            boolean key = (m[1] & 1) != 0;
                            long pts = u64(m, 2);
                            synchronized (s.lock) {                    // ACK: báo khung mới nhất đã nhận (luồng ghi gửi ~0,1 s/lần)
                                boolean wake = !s.ptsNew || key;
                                s.pts = pts;
                                s.ptsNew = true;
                                if (key) s.ackNow = true;
                                if (wake) s.lock.notifyAll();
                            }
                            hadVideo = true;
                            frames++;
                            bytes += m.length - 10;
                            VideoSink vs = sink;
                            if (vs != null && !closed) vs.onVideoFrame(m, 10, m.length - 10, key);
                        }
                    } else if (type == S_AUDIO) {
                        if (m.length > 9 && !parked) {
                            long pts = u64(m, 1);
                            AudioSink as = audioSink;
                            if (as != null && !closed) as.onAudioFrame(pts, m, 9, m.length - 9);
                        }
                    } else {
                        handle(s, type, m);
                    }
                }
                if (now - statT >= 1000) {
                    long dt = now - statT;
                    int rf = rtcFrames.getAndSet(0);
                    long rby = rtcBytes.getAndSet(0);
                    final int fps = (int) Math.round((frames + rf) * 1000.0 / dt), kbps = (int) ((bytes + rby) * 8 / dt), ping = uiPing(s);
                    final boolean direct = !s.ws;
                    final JSONObject sv = s.server;
                    post(l -> l.onStats(fps, kbps, ping, direct, sv));
                    statT = now;
                    frames = 0;
                    bytes = 0;
                }
            }
        } finally {
            RtcBridge rb = rtcBridge;
            if (rb != null) rb.onRtcSessionEnd();
            kill(s);
            if (cur == s) cur = null;
        }
    }

    private void handle(Session s, int type, byte[] m) throws Exception {
        switch (type) {
            case S_WELCOME: {
                final JSONObject j = json(m);
                int w = j.optInt("w", 0), h = j.optInt("h", 0);
                final boolean direct = !s.ws;
                lastWelcome = j;                                           // 04/12d · nhớ welcome + cỡ hình cho phiên đậu
                lastDirect = direct;
                if (w > 0 && h > 0) { lastW = w; lastH = h; }
                VideoSink vs = sink;
                if (vs != null && w > 0 && h > 0 && !closed) vs.onVideoFormat(w, h);
                s.ready = true;
                try { prefs.edit().putString(pathKey(), s.key).apply(); } catch (Exception ignored) { }
                if (!preview && (tileKbps > 0 || limitPending)) { limitPending = false; sendLimit(); }   // 18/11: ô "nhiều máy" có trần kbps (HELLO không có trường này)
                post(l -> l.onWelcome(j, direct));
                break;
            }
            case S_SIZE: {
                JSONObject j = json(m);
                int w = j.optInt("w", 0), h = j.optInt("h", 0);
                if (w > 0 && h > 0) { lastW = w; lastH = h; }              // 04/12d · cập nhật cỡ hình kể cả lúc đang đậu
                VideoSink vs = sink;
                if (vs != null && w > 0 && h > 0 && !closed) vs.onVideoFormat(w, h);
                break;
            }
            case S_CLIP: {
                final String t = new String(m, 1, m.length - 1, StandardCharsets.UTF_8);
                post(l -> l.onClipboard(t));
                break;
            }
            case S_PONG: {
                if (m.length >= 9) {
                    long rtt = SystemClock.elapsedRealtime() - u64(m, 1);
                    if (rtt >= 0 && rtt < 60000) s.ping = (int) rtt;
                }
                break;
            }
            case S_MACRO: { final JSONObject r = json(m); post(l -> l.onMacro(r)); break; }
            case S_AUDIO_INFO: {
                final JSONObject j = json(m);
                lastAudioInfo = j;
                AudioSink as = audioSink;
                if (as != null && !closed) as.onAudioInfo(j);
                break;
            }
            case S_STATS: {
                JSONObject j = json(m);
                s.server = j;
                s.serverAt = SystemClock.uptimeMillis();
                if (j.has("ime")) {                                        // 22/11 · máy PC: ô nhập chữ được chọn / bỏ chọn → báo ngay để bật / tắt bàn phím
                    final int on = j.optInt("ime", 0) == 1 ? 1 : 0;
                    final boolean pw = j.optInt("pw", 0) == 1;
                    if (on != s.ime) { s.ime = on; post(l -> l.onRemoteIme(on == 1, pw)); }
                }
                break;
            }
            case S_IME: {                                                  // 12/12c · #112: ô nhập chữ trong máy vừa được chọn / bỏ chọn
                final JSONObject j = json(m);
                post(l -> l.onPhoneIme(j));
                break;
            }
            case S_RTC: {                                                  // 06/12a: báo hiệu đường UDP (answer / err / down)
                final JSONObject j = json(m);
                RtcBridge rb = rtcBridge;
                if (rb != null && !closed) rb.onRtcServerMsg(j);
                break;
            }
            case S_ERROR: {
                JSONObject j = json(m);
                String code = j.isNull("code") ? "INTERNAL" : j.optString("code", "INTERNAL");
                String msg = j.isNull("msg") ? "" : j.optString("msg", "");
                if (preview && ("PREVIEW_LIMIT".equals(code) || "KICKED".equals(code))) throw new Stop(code, msg);   // nhường chỗ → thôi, không giành lại
                throw serverError(code, msg, j);
            }
            default:
                break;                                                     // kiểu tin lạ → bỏ qua
        }
    }

    private static Exception serverError(String code, String msg, JSONObject j) {
        switch (code) {
            case "KICKED":
                return new Stop(code, msg.isEmpty() ? Ui.L("Máy đang được mở ở nơi khác.", "This phone was opened somewhere else.") : msg);
            case "AUTH":
                return new Stop(code, msg.isEmpty() ? Ui.L("Phiên đăng nhập hết hạn, hãy đăng nhập lại.", "Session expired, please log in again.") : msg);
            case "NOT_YOURS":
            case "LOCKED":
            case "BAD":
                return new Stop(code, msg.isEmpty() ? Ui.L("Máy chủ từ chối mở máy này.", "The server refused to open this phone.") : msg);
            case "OFFLINE": {                                               // máy có thể đã chuyển máy chủ → hỏi lại đường nối
                // 16/11: máy chủ báo kèm boot = 1 (máy đang được bật lại → hỏi lại đều 5 giây) · fix = "reboot" (cần khách bấm Khởi động lại
                // máy → hỏi thưa hơn, 12 giây) — màn điều khiển nhận qua onProblemX.
                boolean boot = j != null && j.optInt("boot", 0) == 1, fix = j != null && "reboot".equals(j.optString("fix", ""));
                return new Retry(code, msg.isEmpty() ? Ui.L("Máy chưa sẵn sàng.", "The phone is not ready.") : msg, true, boot ? 5000 : fix ? 12000 : 0, j);
            }
            case "MAINT":
                return new Retry(code, msg.isEmpty() ? Ui.L("Hệ thống đang bảo trì.", "Under maintenance.") : msg, false, 10000);
            default:                                                        // BUSY, INTERNAL…
                return new Retry(code, msg.isEmpty() ? Ui.L("Máy chủ đang bận, thử lại…", "Server busy, retrying…") : msg, false, 0);
        }
    }

    private static byte[] directMessage(DataInputStream in) throws IOException {
        int n = in.readInt();
        if (n < 1 || n > MAX_MSG) throw new IOException("bad frame length " + n);
        byte[] m = new byte[n];
        in.readFully(m);
        return m;
    }

    /** 1 tin nhị phân WebSocket (ghép mảnh, tự trả lời ping). null = tin chữ / rỗng (bỏ qua). */
    private byte[] wsMessage(Session s, DataInputStream in) throws IOException {
        ByteArrayOutputStream frag = null;
        int fragOp = 0;
        while (true) {
            int b0 = in.readUnsignedByte(), b1 = in.readUnsignedByte();
            boolean fin = (b0 & 0x80) != 0;
            int op = b0 & 0x0F;
            long n = b1 & 0x7F;
            if (n == 126) n = in.readUnsignedShort();
            else if (n == 127) n = in.readLong();
            if (n < 0 || n > MAX_MSG + 16) throw new IOException("ws frame too big");
            byte[] mask = null;
            if ((b1 & 0x80) != 0) { mask = new byte[4]; in.readFully(mask); }
            byte[] d = new byte[(int) n];
            in.readFully(d);
            if (mask != null) for (int i = 0; i < d.length; i++) d[i] ^= mask[i & 3];
            s.lastRx = SystemClock.uptimeMillis();
            if (op == 8) throw new EOFException("ws closed by server");
            if (op == 9) { control(s, new Out(-10, d)); continue; }         // ping → pong cùng nội dung
            if (op == 10) continue;                                         // pong
            if (op == 1 || op == 2) {
                if (fin) return op == 2 ? d : null;
                frag = new ByteArrayOutputStream(Math.max(4096, d.length * 2));
                frag.write(d, 0, d.length);
                fragOp = op;
                continue;
            }
            if (op == 0) {
                if (frag == null) continue;
                frag.write(d, 0, d.length);
                if (frag.size() > MAX_MSG + 16) throw new IOException("ws message too big");
                if (fin) {
                    byte[] all = frag.toByteArray();
                    frag = null;
                    if (fragOp == 2) return all;
                }
                continue;
            }
            throw new IOException("ws opcode " + op);
        }
    }

    private static void control(Session s, Out o) {
        synchronized (s.lock) { s.q.addFirst(o); s.lock.notifyAll(); }
    }

    // ================================================================ luồng ghi (BRS-tx): hàng đợi + PING + ACK + gộp lệnh kéo

    private void writer(Session s) {
        try { android.os.Process.setThreadPriority(prio()); } catch (Throwable ignored) { }
        long nextPing = SystemClock.uptimeMillis() + 100;
        try {
            while (true) {
                int type = 0;
                byte[] p = null;
                boolean last = false;
                boolean doFallback = false;
                synchronized (s.lock) {
                    while (true) {
                        if (s.dead) return;
                        if (s.rtcFallback) {                         // 06/12b: về TCP / đỗ nền / đóng → gửi cancel/up qua TCP trước khi gửi BYE hay tin mới
                            s.rtcFallback = false;
                            doFallback = true;
                            break;
                        }
                        long now = SystemClock.uptimeMillis();
                        if (s.bye) { type = C_BYE; p = null; last = true; break; }
                        if (now >= nextPing) {
                            type = C_PING;
                            p = u64b(SystemClock.elapsedRealtime());
                            nextPing = now + 2000;
                            break;
                        }
                        if (now - s.lastRx > DEAD_MS + 1000) throw new IOException("dead link");
                        long wait = nextPing - now;
                        if (s.ptsNew) {
                            RtcBridge rb = rtcBridge;
                            if (rb != null && rb.isRtcOn()) {
                                s.ptsNew = false;
                                s.ackNow = false;
                            } else {
                                long due = s.ackNow ? now : s.ackAt + 100;
                                if (now >= due) {
                                    type = C_ACK;
                                    p = u64b(s.pts);
                                    s.ptsNew = false;
                                    s.ackNow = false;
                                    s.ackAt = now;
                                    break;
                                }
                                wait = Math.min(wait, due - now);
                            }
                        }
                        Object head = s.q.peekFirst();
                        if (head instanceof Move) {
                            Move mv = (Move) head;
                            long due = s.moveAt[mv.p] + 8;
                            if (now >= due) {
                                s.q.pollFirst();
                                if (s.moving[mv.p] == mv) s.moving[mv.p] = null;
                                s.moveAt[mv.p] = now;
                                type = C_TOUCH;
                                p = touchBytes(TOUCH_MOVE, mv.p, mv.x, mv.y);
                                break;
                            }
                            wait = Math.min(wait, due - now);
                        } else if (head != null) {
                            Out o = (Out) s.q.pollFirst();
                            type = o.type;
                            p = o.p;
                            break;
                        }
                        s.lock.wait(Math.max(1, wait));
                    }
                }
                if (doFallback) {
                    flushDcToTcp(s);
                    continue;
                }
                if (isRtcInputType(type)) {
                    RtcBridge rb = rtcBridge;
                    // 06/12b: giữ đường thao tác — chỉ đổi route khi không còn ngón / phím nào đang giữ
                    if (s.downPtrCount == 0 && s.downKey.isEmpty()) {
                        s.routeDc = canRouteDc(rb, SystemClock.uptimeMillis());
                    }
                    if (s.routeDc) {
                        if (rb == null || !rb.sendRtcInput(type, p)) {
                            writeMsg(s, type, p);
                        }
                    } else {
                        writeMsg(s, type, p);
                    }
                    trackInputState(s, type, p);
                } else {
                    writeMsg(s, type, p);
                }
                if (last) return;
            }
        } catch (Exception ignored) {
            // ghi lỗi / đứt → phiên kết thúc (luồng đọc tự thoát vì socket đã đóng)
        } finally {
            kill(s);
        }
    }

    /** 06/12b: chọn DataChannel "in" ở đầu cử chỉ mới nếu UDP bật + kênh mở + không có dấu hiệu UDP đứng (khung ≤ 1000 ms hoặc máy chủ < 3 fps). */
    private static boolean canRouteDc(RtcBridge rb, long now) {
        if (rb == null || !rb.isRtcOn() || !rb.isRtcDcOpen()) return false;
        long lastFrame = rb.lastRtcFrameAt();
        if (lastFrame > 0L && (now - lastFrame) <= 1000L) return true;
        double sfps = rb.serverFps();
        return sfps >= 0.0 && sfps < 3.0;
    }

    /** 06/12b: cập nhật tập ngón / phím đang giữ (chỉ gọi trên luồng BRS-tx). */
    private static void trackInputState(Session s, int type, byte[] p) {
        if (type == C_TOUCH && p != null && p.length >= 6) {
            int act = p[0] & 0xFF;
            int ptr = p[1] & 0xFF;
            if (ptr < 10) {
                int x = ((p[2] & 0xFF) << 8) | (p[3] & 0xFF);
                int y = ((p[4] & 0xFF) << 8) | (p[5] & 0xFF);
                if (act == TOUCH_DOWN) {
                    if (!s.downPtr[ptr]) s.downPtrCount++;
                    s.downPtr[ptr] = true;
                    s.downX[ptr] = x;
                    s.downY[ptr] = y;
                } else if (act == TOUCH_MOVE) {
                    if (s.downPtr[ptr]) {
                        s.downX[ptr] = x;
                        s.downY[ptr] = y;
                    }
                } else if (act == TOUCH_UP || act == TOUCH_CANCEL) {
                    if (s.downPtr[ptr]) {
                        s.downPtr[ptr] = false;
                        s.downPtrCount--;
                    }
                }
            }
        } else if (type == C_KEY && p != null && p.length >= 9) {
            int act = p[0] & 0xFF;
            int code = ((p[1] & 0xFF) << 24) | ((p[2] & 0xFF) << 16) | ((p[3] & 0xFF) << 8) | (p[4] & 0xFF);
            int meta = ((p[5] & 0xFF) << 24) | ((p[6] & 0xFF) << 16) | ((p[7] & 0xFF) << 8) | (p[8] & 0xFF);
            if (act == KEY_DOWN) {
                s.downKey.put(code, meta);
            } else if (act == KEY_UP) {
                s.downKey.remove(code);
            }
        }
    }

    /** 06/12b: khi về TCP / đỗ nền / đóng mà route đang là DC và còn ngón / phím giữ → gửi cancel / up qua TCP, xoá tập, về TCP. */
    private static void flushDcToTcp(Session s) throws IOException {
        if (!s.routeDc) return;
        if (s.downPtrCount > 0) {
            for (int ptr = 0; ptr < 10; ptr++) {
                if (s.downPtr[ptr]) {
                    s.downPtr[ptr] = false;
                    writeMsg(s, C_TOUCH, touchBytes(TOUCH_CANCEL, ptr, s.downX[ptr], s.downY[ptr]));
                }
            }
            s.downPtrCount = 0;
        }
        if (!s.downKey.isEmpty()) {
            for (Map.Entry<Integer, Integer> e : s.downKey.entrySet()) {
                writeMsg(s, C_KEY, keyBytes(KEY_UP, e.getKey(), e.getValue()));
            }
            s.downKey.clear();
        }
        s.routeDc = false;
    }

    /** 06/12a: 6 loại thao tác được phép đi DataChannel "in" (khớp RTC_INPUT máy chủ / STREAM-PROTOCOL §7b). */
    private static boolean isRtcInputType(int type) {
        return type == C_TOUCH || type == C_KEY || type == C_TEXT
                || type == C_SCROLL || type == C_CMD || type == C_CLIP;
    }

    /** Ghi 1 tin: trực tiếp = [len u32][type][payload]; WebSocket = khung nhị phân có mặt nạ [type][payload]. type < 0 = khung điều khiển WS (opcode = −type). */
    private static void writeMsg(Session s, int type, byte[] p) throws IOException {
        int n = p == null ? 0 : p.length;
        byte[] f;
        if (!s.ws) {
            if (type < 0) return;
            int len = n + 1;
            f = new byte[4 + len];
            f[0] = (byte) (len >>> 24);
            f[1] = (byte) (len >>> 16);
            f[2] = (byte) (len >>> 8);
            f[3] = (byte) len;
            f[4] = (byte) type;
            if (n > 0) System.arraycopy(p, 0, f, 5, n);
        } else {
            boolean ctl = type < 0;
            int plen = n + (ctl ? 0 : 1);
            int hl = plen < 126 ? 2 : plen < 65536 ? 4 : 10;
            f = new byte[hl + 4 + plen];
            f[0] = (byte) (0x80 | (ctl ? -type : 2));
            if (plen < 126) {
                f[1] = (byte) (0x80 | plen);
            } else if (plen < 65536) {
                f[1] = (byte) (0x80 | 126);
                f[2] = (byte) (plen >>> 8);
                f[3] = (byte) plen;
            } else {
                f[1] = (byte) (0x80 | 127);
                long L = plen;
                for (int i = 0; i < 8; i++) f[2 + i] = (byte) (L >>> (56 - 8 * i));
            }
            byte[] mk = new byte[4];
            RND.nextBytes(mk);
            System.arraycopy(mk, 0, f, hl, 4);
            int o = hl + 4, i = 0;
            if (!ctl) { f[o] = (byte) (type ^ mk[0]); i = 1; }
            for (int j = 0; j < n; j++, i++) f[o + i] = (byte) (p[j] ^ mk[i & 3]);
        }
        s.out.write(f);
        s.out.flush();
    }

    /** Đóng phiên (không bao giờ gọi trên luồng giao diện: đóng TLS có thể ghi mạng). Đóng TCP trước để gỡ mọi lệnh đọc/ghi đang chờ. */
    private static void kill(Session s) {
        if (s == null) return;
        s.dead = true;
        synchronized (s.lock) { s.lock.notifyAll(); }
        closeQuietly(s.raw);
        closeQuietly(s.sock);
    }

    private static void closeQuietly(Socket s) {
        if (s == null) return;
        try { s.close(); } catch (Exception ignored) { }
    }

    private interface UiCall { void run(Listener l); }

    private void post(UiCall r) {
        main.post(() -> {
            Listener l = ui;
            if (!closed && l != null) r.run(l);
        });
    }

    // ================================================================ tiện ích

    private static int u16(float v) {
        if (Float.isNaN(v)) v = 0f;
        return Math.max(0, Math.min(65535, (int) (v * 65535f + 0.5f)));
    }

    private static byte[] touchBytes(int action, int pointer, int x, int y) {
        return new byte[]{(byte) action, (byte) pointer, (byte) (x >>> 8), (byte) x, (byte) (y >>> 8), (byte) y};
    }

    private static byte[] keyBytes(int action, int code, int meta) {
        return new byte[]{(byte) action, (byte) (code >>> 24), (byte) (code >>> 16), (byte) (code >>> 8), (byte) code,
                (byte) (meta >>> 24), (byte) (meta >>> 16), (byte) (meta >>> 8), (byte) meta};
    }

    private static byte[] u64b(long v) {
        byte[] b = new byte[8];
        for (int i = 0; i < 8; i++) b[i] = (byte) (v >>> (56 - 8 * i));
        return b;
    }

    private static long u64(byte[] b, int off) {
        long v = 0;
        for (int i = 0; i < 8; i++) v = (v << 8) | (b[off + i] & 0xFFL);
        return v;
    }

    private static JSONObject json(byte[] m) {
        try { return new JSONObject(new String(m, 1, m.length - 1, StandardCharsets.UTF_8)); }
        catch (Exception e) { return new JSONObject(); }
    }

    /** 1 / true / "1" / "true" → đúng. */
    private static boolean truthy(Object o) {
        if (o instanceof Boolean) return (Boolean) o;
        if (o instanceof Number) return ((Number) o).intValue() != 0;
        return o != null && ("1".equals(String.valueOf(o).trim()) || "true".equalsIgnoreCase(String.valueOf(o).trim()));
    }

    /** Chuỗi trong JSON; thiếu / null → "". */
    private static String str(JSONObject o, String k) {
        if (o == null || o.isNull(k)) return "";
        return o.optString(k, "");
    }

    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder(b.length * 2);
        for (byte x : b) s.append(Character.forDigit((x >> 4) & 0xF, 16)).append(Character.forDigit(x & 0xF, 16));
        return s.toString();
    }

    // ================================================================ kiểu dữ liệu nội bộ

    private static final class Session {
        final Socket raw, sock;
        final InputStream in;
        final OutputStream out;
        final boolean ws;
        final String key;
        final Object lock = new Object();
        final ArrayDeque<Object> q = new ArrayDeque<>();     // Out hoặc Move
        final Move[] moving = new Move[10];                  // lệnh kéo đang chờ gửi của từng ngón
        final long[] moveAt = new long[10];                  // lúc gửi lệnh kéo gần nhất của từng ngón
        volatile boolean ready = false, dead = false;
        volatile long lastRx;
        volatile long lastTcpVid = 0;                        // 06/12a: lúc nhận S_VIDEO TCP gần nhất (canh lỗi trước "on")
        volatile int ping = -1;
        volatile JSONObject server;
        volatile long serverAt = 0;                          // 06/12a: lúc nhận S_STATS gần nhất (canh đứng hình UDP)
        int ime = -1;                                        // 22/11 · máy PC: ô nhập chữ đang được chọn? (-1 = chưa biết) — chỉ luồng đọc dùng
        boolean bye = false, ptsNew = false, ackNow = false; // giữ lock
        boolean rtcFallback = false;                         // 06/12b: giữ lock — báo BRS-tx xả ngón / phím giữ trên DC về TCP
        long pts = 0, ackAt = 0;                             // giữ lock
        // 06/12b: trạng thái định tuyến thao tác (chỉ luồng BRS-tx đọc / ghi)
        boolean routeDc = false;
        final boolean[] downPtr = new boolean[10];
        final int[] downX = new int[10];
        final int[] downY = new int[10];
        int downPtrCount = 0;
        final LinkedHashMap<Integer, Integer> downKey = new LinkedHashMap<>();

        Session(Socket raw, Socket sock, InputStream in, OutputStream out, boolean ws, String key) {
            this.raw = raw;
            this.sock = sock;
            this.in = in;
            this.out = out;
            this.ws = ws;
            this.key = key;
        }
    }

    private static final class Move {
        final int p;
        int x, y;
        Move(int p, int x, int y) { this.p = p; this.x = x; this.y = y; }
    }

    private static final class Out {
        final int type;
        final byte[] p;
        Out(int type, byte[] p) { this.type = type; this.p = p; }
    }

    private static final class Path {
        final boolean ws;
        final String host, key;
        final int port, timeout;
        Path(boolean ws, String host, int port, int timeout, String key) {
            this.ws = ws;
            this.host = host;
            this.port = port;
            this.timeout = timeout;
            this.key = key;
        }
    }

    /** Dừng hẳn (không tự nối lại). */
    private static final class Stop extends Exception {
        final String code, msg;
        Stop(String code, String msg) { super(code + ": " + msg); this.code = code; this.msg = msg; }
    }

    /** Lỗi tạm: tự thử lại (refetch = hỏi lại máy chủ nào; delay > 0 = chờ lâu hơn bình thường). */
    private static final class Retry extends Exception {
        final String code, msg;
        final boolean refetch;
        final long delay;
        final JSONObject extra;                        // 16/11: gợi ý của máy chủ (fix / boot) — null nếu không có
        Retry(String code, String msg, boolean refetch, long delay) { this(code, msg, refetch, delay, null); }
        Retry(String code, String msg, boolean refetch, long delay, JSONObject extra) {
            super(code + ": " + msg);
            this.code = code;
            this.msg = msg;
            this.refetch = refetch;
            this.delay = delay;
            this.extra = extra;
        }
    }
}
