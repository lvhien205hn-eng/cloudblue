package shop.blueroblox.app;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;

import org.json.JSONArray;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Callable;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

/** Kết nối Supabase (tài khoản, máy, giá) + máy chủ điện thoại (cpapi). Mọi lệnh mạng chạy nền, trả kết quả về luồng giao diện. */
public final class Api {
    public static final String SB = "https://nprftgodswlpzomcttal.supabase.co";
    public static final String KEY = "sb_publishable_qfNcnOMv70nq5LIlYXDJzg_UtdWHVze";
    /** cpapi mặc định — chỉ dùng khi máy chủ chưa báo đường riêng (stream.api). */
    public static final String PHONE = "https://phone.cloudblue.vn";
    public static final String CPAPI = PHONE + "/cpapi";
    /** Web chính. Admin đổi được trong Supabase (settings.data.web) → lần sau đổi tên miền không cần cập nhật app. */
    public static volatile String WEB = "https://cloudblue.vn";
    /** File app trên GitHub (app.json + APK) — dùng khi web không vào được. */
    public static final String GH_DL = "https://raw.githubusercontent.com/lvhien205hn-eng/cloudblue/main/blueroblox-site/download";
    private static volatile boolean siteOk = false;

    /** Nhận tên miền web mới (chỉ link https hợp lệ, không có đường dẫn). */
    static void setWeb(String u) {
        if (u == null) return;
        u = u.trim();
        while (u.endsWith("/")) u = u.substring(0, u.length() - 1);
        if (u.matches("(?i)https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)*\\.[a-z]{2,}")) WEB = u;
    }

    /** Tên miền để hiện cho người dùng (VD cloudblue.vn). */
    public static String webHost() { return WEB.replaceFirst("(?i)^https://(www\\.)?", ""); }

    /** Bảng settings (ngân hàng, tên miền web…). Chạy nền. */
    public static JSONObject site() throws Exception {
        Object o = get("settings?id=eq.1&select=data");
        JSONArray a = o instanceof JSONArray ? (JSONArray) o : new JSONArray();
        JSONObject d = a.length() > 0 ? a.getJSONObject(0).optJSONObject("data") : null;
        if (d == null) d = new JSONObject();
        setWeb(d.optString("web", null));
        // 28/12 · #106: bản CH Play đọc mức riêng min_app_play (admin › 📲 Ứng dụng › « App CH Play tối thiểu »); thiếu khoá = không ép
        minAndroid = d.optString(PLAY ? "min_app_play" : "min_app_android", "").trim();
        tiers = d.optJSONArray("cp_tiers");                 // 🎴 thẻ gói cấu hình (admin chỉnh trên web)
        siteData = d;                                       // 21/11f · bảo trì riêng VPS GPU (pc_maint) + kênh liên hệ shop (linkDc / linkTg / linkZl)
        siteOk = true;
        return d;
    }

    /** 21/11f · settings.data lần đọc gần nhất (rỗng nếu chưa đọc được). */
    public static volatile JSONObject siteData = new JSONObject();

    /** 25/12 · Bản CH Play (đang thử kín): chặn TẠO mã chia sẻ / chuyển nhượng máy (chống lừa đảo). Mở lại khi lên chính thức:
     *  settings.data.play_share = true (không cần build lại). Chưa đọc được settings → vẫn chặn. Bản web: luôn false (không đổi gì). */
    public static boolean playNoShare() {
        if (!PLAY) return false;
        JSONObject d = siteData;
        return d == null || !d.optBoolean("play_share", false);
    }

    /** 21/11f · Bảo trì riêng VPS GPU đang bật (admin bật ở web: Cài đặt → Bảo trì) → câu báo cho khách; không bảo trì → "". */
    public static String pcMaintMsg() {
        JSONObject d = siteData;
        if (d == null || !d.optBoolean("pc_maint", false)) return "";
        String m = d.optString("pc_maint_msg", "").trim();
        if (m.length() > 200) m = m.substring(0, 200);
        return Ui.L("🛠️ VPS GPU đang bảo trì", "🛠️ GPU VPS is under maintenance") + (m.isEmpty() ? "" : " — " + m) + ". "
                + Ui.L("Máy và dữ liệu của bạn vẫn giữ nguyên.", "Your machine and data are kept.");
    }

    /** 1 lần mỗi lần mở app (nền): lấy tên miền web hiện tại. Lỗi thì bỏ qua, dùng tên miền mặc định. */
    public static void siteOnce() { if (!siteOk) try { site(); } catch (Exception ignored) { } }

    static void siteSeed(JSONObject d) {
        if (siteOk || d == null) return;
        setWeb(d.optString("web", null));
        tiers = d.optJSONArray("cp_tiers");
        siteData = d;
    }

    private static final ExecutorService POOL = Executors.newFixedThreadPool(4);
    private static final ExecutorService FAST = Executors.newCachedThreadPool(r -> {
        Thread t = new Thread(r, "BRS-fast");
        t.setDaemon(true);
        return t;
    });
    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static Context app;
    private static SharedPreferences prefs;

    public static String access = "", refresh = "", uid = "", email = "", version = "1";
    /** Máy chủ báo app đã cũ (lỗi APP_OUTDATED) → bắt buộc cập nhật. minAndroid = bản tối thiểu admin đặt: settings.data.min_app_android (bản web) hoặc settings.data.min_app_play (bản CH Play). */
    public static volatile boolean outdated = false;
    public static volatile String minAndroid = "";
    /** 🎴 Thẻ gói cấu hình (settings.data.cp_tiers) — null = dùng 5 gói mặc định. */
    public static volatile JSONArray tiers = null;
    /** Màn đang mở đăng ký: có APP_OUTDATED → hiện ngay hộp "Bắt buộc cập nhật". */
    public static volatile Runnable onOutdated = null;

    /** "1.44" < "1.45" (so từng số, thiếu số = 0: "1.45" = "1.45.0" — giống máy chủ). Chuỗi lạ → false (không chặn nhầm). */
    public static boolean verLt(String a, String b) {
        java.util.regex.Matcher ma = java.util.regex.Pattern.compile("\\d+").matcher(a == null ? "" : a);
        java.util.regex.Matcher mb = java.util.regex.Pattern.compile("\\d+").matcher(b == null ? "" : b);
        java.util.List<Long> x = new java.util.ArrayList<>(), y = new java.util.ArrayList<>();
        try { while (ma.find()) x.add(Long.parseLong(ma.group())); while (mb.find()) y.add(Long.parseLong(mb.group())); } catch (Exception e) { return false; }
        if (x.isEmpty() || y.isEmpty()) return false;
        for (int i = 0; i < Math.max(x.size(), y.size()); i++) {
            long p = i < x.size() ? x.get(i) : 0, q = i < y.size() ? y.get(i) : 0;
            if (p != q) return p < q;
        }
        return false;
    }

    /** App phải cập nhật mới dùng tiếp: máy chủ đã báo APP_OUTDATED, hoặc bản đang chạy thấp hơn mức admin đặt. */
    public static boolean mustUpdate() { return outdated || (minAndroid != null && !minAndroid.isEmpty() && verLt(version, minAndroid)); }
    public static long expiresAt = 0;

    public interface Cb<T> { void ok(T v); }
    public interface Err { void fail(String msg); }
    public interface Job<T> { T run() throws Exception; }

    public static class ApiError extends Exception {
        public final int status;
        public ApiError(int status, String msg) { super(msg); this.status = status; }
    }

    /** Bản CH Play (tên gói vn.cloudblue.app): không nạp / thuê / gia hạn / hoa hồng trong app, không link ra trang mua trên web,
     *  ẩn Clone + Root, cập nhật qua Google Play. Bản web (shop.blueroblox.app) giữ nguyên đủ tính năng. */
    public static boolean PLAY = false;
    /** Mua trong app được không (số dư · Nạp tiền · Thuê · Gia hạn · Nâng cấp · mã giảm giá · trả bằng Blue).
     *  Bản web: luôn có. Bản CH Play: có khi bản build có PlayPay (nạp qua Google Play Billing, src/play) — mọi khoản mua trong app đều
     *  trả bằng số dư, số dư nạp qua Google Play. Bản CH Play vẫn KHÔNG có: QR ngân hàng / crypto, link ra web, giới thiệu bạn bè. */
    public static boolean SHOP = true;

    /** Trang chính sách: bản CH Play mở trang riêng (quyền riêng tư + điều khoản, không có chỗ mua hàng). */
    public static String policyUrl() { return PLAY ? WEB + "/privacy.html" : WEB + "/#policy"; }

    /** 28/12 · #106: User-Agent gửi máy chủ. Bản CH Play thêm " CBPlay" sau số bản → cổng máy chủ (_req_gate) so với settings.min_app_play thay vì min_app_android. Giữ đầu "BlueRobloxApp/<số>" để mọi chỗ đọc UA cũ vẫn đúng. */
    public static String ua() { return "BlueRobloxApp/" + version + (PLAY ? " CBPlay" : ""); }

    /** Mã thiết bị gửi kèm mọi yêu cầu lên Supabase (header x-cb-dev, SQL v29): nhiều tài khoản trên CÙNG 1 máy là bot gác nhận ra
     *  (chống cày Blue bằng tài khoản clone). Là bản BĂM của Android ID (không gửi mã gốc), chỉ dùng để chống gian lận. */
    public static String DEV = null;

    private static String devId(Context c) {
        String aid = null;
        try { aid = android.provider.Settings.Secure.getString(c.getContentResolver(), android.provider.Settings.Secure.ANDROID_ID); } catch (Exception ignored) { }
        if (aid == null || aid.isEmpty() || "9774d56d682e549c".equals(aid)) {
            aid = prefs.getString("dev_rand", null);
            if (aid == null) { aid = java.util.UUID.randomUUID().toString(); prefs.edit().putString("dev_rand", aid).apply(); }
        }
        try {
            byte[] h = java.security.MessageDigest.getInstance("SHA-256").digest(("cloudblue-dev:" + aid).getBytes(StandardCharsets.UTF_8));
            StringBuilder sb = new StringBuilder("a-");
            for (int k = 0; k < 16; k++) sb.append(String.format("%02x", h[k] & 0xff));
            return sb.toString();
        } catch (Exception e) { return null; }
    }

    // ---------------- 🔒 17/12d · #204: Mã hoá token trong SharedPreferences("auth") bằng AES-GCM (AndroidKeyStore) ----------------
    private static final String AUTH_KEY_ALIAS = "cb_auth_aes_v1";
    private static final String ENC_PREFIX = "enc1:";

    private static javax.crypto.SecretKey authKey() {
        try {
            java.security.KeyStore ks = java.security.KeyStore.getInstance("AndroidKeyStore");
            ks.load(null);
            java.security.Key existing = ks.getKey(AUTH_KEY_ALIAS, null);
            if (existing instanceof javax.crypto.SecretKey) return (javax.crypto.SecretKey) existing;
            javax.crypto.KeyGenerator kg = javax.crypto.KeyGenerator.getInstance(
                    android.security.keystore.KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
            kg.init(new android.security.keystore.KeyGenParameterSpec.Builder(
                    AUTH_KEY_ALIAS,
                    android.security.keystore.KeyProperties.PURPOSE_ENCRYPT | android.security.keystore.KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(android.security.keystore.KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(android.security.keystore.KeyProperties.ENCRYPTION_PADDING_NONE)
                    .setKeySize(256)
                    .build());
            return kg.generateKey();
        } catch (Throwable e) {
            android.util.Log.w("CloudBlueAuth", "AndroidKeyStore unavailable, falling back to plain prefs: " + e.getMessage());
            return null;
        }
    }

    private static String encTok(String plain) {
        if (plain == null || plain.isEmpty()) return "";
        try {
            javax.crypto.SecretKey k = authKey();
            if (k == null) return plain;
            javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
            c.init(javax.crypto.Cipher.ENCRYPT_MODE, k);
            byte[] iv = c.getIV();
            byte[] ct = c.doFinal(plain.getBytes(StandardCharsets.UTF_8));
            byte[] out = new byte[iv.length + ct.length];
            System.arraycopy(iv, 0, out, 0, iv.length);
            System.arraycopy(ct, 0, out, iv.length, ct.length);
            return ENC_PREFIX + android.util.Base64.encodeToString(out, android.util.Base64.NO_WRAP);
        } catch (Throwable e) {
            android.util.Log.w("CloudBlueAuth", "AES-GCM encrypt failed, keeping plain fallback: " + e.getMessage());
            return plain;
        }
    }

    private static String decTok(String stored) {
        if (stored == null || stored.isEmpty()) return "";
        if (!stored.startsWith(ENC_PREFIX)) return stored;
        try {
            javax.crypto.SecretKey k = authKey();
            if (k == null) return "";
            byte[] raw = android.util.Base64.decode(stored.substring(ENC_PREFIX.length()), android.util.Base64.NO_WRAP);
            if (raw.length <= 12) return "";
            javax.crypto.Cipher c = javax.crypto.Cipher.getInstance("AES/GCM/NoPadding");
            c.init(javax.crypto.Cipher.DECRYPT_MODE, k, new javax.crypto.spec.GCMParameterSpec(128, raw, 0, 12));
            return new String(c.doFinal(raw, 12, raw.length - 12), StandardCharsets.UTF_8);
        } catch (Throwable e) {
            android.util.Log.w("CloudBlueAuth", "AES-GCM decrypt failed: " + e.getMessage());
            return "";
        }
    }

    static String seal(String s) {
        String e = encTok(s);
        return e != null && e.startsWith(ENC_PREFIX) ? e : "";
    }

    static String open(String s) {
        return s != null && s.startsWith(ENC_PREFIX) ? decTok(s) : "";
    }

    public static void init(Context c) {
        PLAY = "vn.cloudblue.app".equals(c.getPackageName());
        SHOP = !PLAY || PlayPay.ON;                      // ▶️ bản CH Play: mở lại mua hàng khi có nạp qua Google Play
        Guard.check(c);                                 // 🔒 1.115: app bị sửa / ký lại → chặn mọi kết nối (Guard.java)
        if (prefs != null) return;
        app = c.getApplicationContext();
        prefs = c.getApplicationContext().getSharedPreferences("auth", Context.MODE_PRIVATE);
        DEV = devId(c.getApplicationContext());
        String rawAccess = prefs.getString("access", "");
        String rawRefresh = prefs.getString("refresh", "");
        access = decTok(rawAccess);
        refresh = decTok(rawRefresh);
        // Tự chuyển dữ liệu token plaintext cũ sang mã hoá AES-GCM mà không bắt khách đăng nhập lại
        if ((!rawAccess.isEmpty() && !rawAccess.startsWith(ENC_PREFIX))
                || (!rawRefresh.isEmpty() && !rawRefresh.startsWith(ENC_PREFIX))) {
            String ea = encTok(access), er = encTok(refresh);
            if ((access.isEmpty() || ea.startsWith(ENC_PREFIX)) && (refresh.isEmpty() || er.startsWith(ENC_PREFIX))) {
                prefs.edit().putString("access", ea).putString("refresh", er).apply();
            }
        }
        uid = prefs.getString("uid", "");
        email = prefs.getString("email", "");
        expiresAt = prefs.getLong("exp", 0);
        try { version = c.getPackageManager().getPackageInfo(c.getPackageName(), 0).versionName; } catch (Exception ignored) { }
    }

    public static boolean loggedIn() { return refresh != null && !refresh.isEmpty(); }

    /** Chạy việc mạng ở luồng nền. */
    public static <T> void bg(Job<T> job, Cb<T> ok, Err err) {
        POOL.execute(() -> {
            try {
                T v = job.run();
                MAIN.post(() -> { if (ok != null) ok.ok(v); });
            } catch (Exception e) {
                String m = friendly(e);
                MAIN.post(() -> { if (err != null) err.fail(m); });
            }
        });
    }

    /** Chạy việc mạng mở app ở bể riêng (không xếp sau việc phụ của POOL). */
    public static <T> void bgFast(Job<T> job, Cb<T> ok, Err err) {
        FAST.execute(() -> {
            try {
                T v = job.run();
                MAIN.post(() -> { if (ok != null) ok.ok(v); });
            } catch (Exception e) {
                String m = friendly(e);
                MAIN.post(() -> { if (err != null) err.fail(m); });
            }
        });
    }

    public static void ui(Runnable r) { MAIN.post(r); }

    /** 16/11 · như bg nhưng chạy ở luồng RIÊNG — cho việc chờ lâu (chờ máy khởi động lại vài phút) khỏi chiếm chỗ của các lệnh mạng
     *  thường (bể chỉ có 4 luồng: bị chiếm hết thì cả app đứng chờ). */
    public static <T> void bgLong(Job<T> job, Cb<T> ok, Err err) {
        Thread t = new Thread(() -> {
            try {
                T v = job.run();
                MAIN.post(() -> { if (ok != null) ok.ok(v); });
            } catch (Exception e) {
                String m = friendly(e);
                MAIN.post(() -> { if (err != null) err.fail(m); });
            }
        }, "BRS-long");
        t.setDaemon(true);
        t.start();
    }

    // ---------------- HTTP ----------------
    public static class Res {
        public int code; public byte[] body; public String cookie;
        public String text() { return new String(body, StandardCharsets.UTF_8); }
    }

    // ---------------- 🔒 1.115: GHIM CHỨNG CHỈ máy chủ tiền (Supabase) ----------------
    /** Công cụ bắt / sửa gói tin (HttpCanary, Reqable, mitmproxy chạy trong Termux…) phải cài một "chứng chỉ giả" vào máy (máy root cài
     *  thẳng vào kho hệ thống) để đọc / sửa dữ liệu máy chủ gửi về. Với Supabase, app CHỈ nhận chuỗi chứng chỉ đi lên các tổ chức cấp
     *  chứng chỉ công khai lớn bên dưới (Cloudflare / Supabase / AWS đang dùng) → chứng chỉ giả bị từ chối, app báo "Kết nối không an toàn".
     *  Mã pin = SHA-256 (base64) khoá công khai (SPKI) của chứng chỉ GỐC — công khai, không bí mật.
     *  An toàn: máy vẫn kiểm chứng chỉ như thường trước; tới PIN_UNTIL thì tự bỏ ghim (không bao giờ khoá chết app — nhớ ra bản mới gia hạn);
     *  dựng bộ ghim lỗi trên máy lạ → dùng kết nối thường (không chặn nhầm khách thật). Không ghim cloudblue.vn / máy chủ điện thoại. */
    private static final String SB_HOST = SB.replaceFirst("^https://", "");
    private static final long PIN_UNTIL = 1817078400000L;                  // 01/08/2027 00:00 UTC
    private static final java.util.Set<String> PINS = new java.util.HashSet<>(java.util.Arrays.asList(
            "C5+lpZ7tcVwmwQIMcRtPbsQtWLABXhQzejna0wHFr8M=", "diGVwiVYbubAI3RW4hB9xU8e/CH2GnkuvVFZE8zmgzI=",     // Let's Encrypt ISRG X1, X2
            "hxqRlPTu1bMS/0DITB1SSu0vd4u/8l8TjPgfaAp63Gc=", "QXnt2YHvdHR3tJYmQIr0Paosp6t/nggsEGD4QJZ3Q0g=",     // Google Trust Services R1, R3
            "mEflZT5enoR1FuXLgYYGqnVEoZvmf9c2bVBpiOjYQ0c=",                                                     // GTS R4 (Cloudflare WE1)
            "cGuxAXyFXFkWm61cF4HPWX8S0srS9j0aSqN0k4AP+4A=", "aCdH+LpiG4fN07wpXtXKvOciocDANj0daLOJKNJ4fx4=",     // GlobalSign R3, R6
            "rn+WLLnmp9v3uDP7GPqbcaiRdd+UnCMrap73yz3yu/w=", "4EoCLOMvTM8sf2BGKHuCijKpCfXnUUR/g/0scfb9gXM=",     // GlobalSign R46, E46
            "CLOmM1/OXvSPjw5UOYbAf9GKOxImEp9hhku9W90fHMk=", "fg6tdrtoGdwvVFEahDVPboswe53YIFjqbABPAdndpd8=",     // GlobalSign ECC R4, R5
            "0cRTd+vc1hjNFlHcLgLCHXUeWqn80bNDH/bs9qMTSPo=", "oyD01TTXvpfBro3QSZc1vIlcMjrdLTiL/M9mLCPX+Zo=",     // SSL.com RSA, ECC
            "K89VOmb1cJAN3TK6bf4ezAbJGC1mLcG2Dh97dnwr3VQ=", "G/ANXI8TwJTdF+AFBM8IiIUPEv0Gf6H5LA/b9guG4yE=",     // SSL.com TLS RSA / ECC 2022
            "x4QzPSC810K5/cMjb05Qm4k3Bw5zBn4lTdO/nEW/Td4=", "ICGRfpgmOUXIWcQ/HXPLQTkFPEFPoDyjvH7ohhQpjzs=",     // Sectigo USERTrust RSA, ECC
            "grX4Ta9HpZx6tSHkmCrvpApTQGo67CYDnvprLg5yRME=", "58qRu/uxh4gFezqAcERupSkRYBlBAvfcw7mEjGPLnNU=",     // COMODO RSA, ECC
            "Douxi77vs4G+Ib/BogbTFymEYq0QSFXwSgVCaZcI09Q=", "sLVjNUaFYfW7n6EtgBeEpjOlcnBdNPMrZDRF36iwBdE=",     // Sectigo Public Server R46, E46
            "i7WTqTvh0OioIruIfFR4kMPnBqrS2rdiVPl/s2uC/CY=", "uUwZgwDOxcBXrQcntwu+kYFpkiVkOaezL0WYEZ3anJc=",     // DigiCert Global G2, G3
            "ape1HIIZ6T5d7GS61YBs3rD4NVvkfnVwELcCRW4Bqv0=", "oC+voZLIy4HLE0FVT5wFtxzKKokLDRKY1oNkfJYe+98=",     // DigiCert TLS RSA4096 / ECC P384 G5
            "++MBgDH5WGvL9Bcn5Be30cRcL0f5O+NyoXuWtQdX1aI=", "f0KW/FtqTjs108NpYj42SrGvOB2PpxIVM8nWxjPqJGE=",     // Amazon Root CA 1, 2
            "NqvDJlas/GRcYbcWE8S/IceH9cq77kg0jVhZeAPXq8k=", "9+ze1cZgR9KO1kZrVDxA4HQ6voHRCSVNz4RdTCx4U8U=",     // Amazon Root CA 3, 4
            "KwccWaCgrnaw6tsrrSO61FgLacNgG2MMLq8GE6+oP5I="));                                                   // Starfield Services G2 (AWS)
    private static volatile javax.net.ssl.SSLSocketFactory sbSsl = null;
    private static volatile boolean sbSslTried = false;

    /** Bộ kết nối có ghim cho Supabase (dựng 1 lần). Dựng lỗi → null → dùng kết nối thường. */
    private static javax.net.ssl.SSLSocketFactory sbSsl() {
        if (sbSslTried) return sbSsl;
        synchronized (Api.class) {
            if (!sbSslTried) {
                try {
                    javax.net.ssl.TrustManagerFactory f = javax.net.ssl.TrustManagerFactory.getInstance(javax.net.ssl.TrustManagerFactory.getDefaultAlgorithm());
                    f.init((java.security.KeyStore) null);
                    javax.net.ssl.X509TrustManager sys = null;
                    for (javax.net.ssl.TrustManager t : f.getTrustManagers()) if (t instanceof javax.net.ssl.X509TrustManager) { sys = (javax.net.ssl.X509TrustManager) t; break; }
                    if (sys != null) {
                        javax.net.ssl.SSLContext ctx = javax.net.ssl.SSLContext.getInstance("TLS");
                        ctx.init(null, new javax.net.ssl.TrustManager[]{new SbPin(sys)}, null);
                        sbSsl = ctx.getSocketFactory();
                    }
                } catch (Exception e) { sbSsl = null; }
                sbSslTried = true;
            }
            return sbSsl;
        }
    }

    /** Máy kiểm chứng chỉ như bình thường (kho chứng chỉ hệ thống, không nhận chứng chỉ người dùng tự cài) + dựng chuỗi tới gốc tin cậy,
     *  rồi đòi chuỗi đó có ít nhất 1 chứng chỉ thuộc bộ ghim. */
    private static final class SbPin implements javax.net.ssl.X509TrustManager {
        private final javax.net.ssl.X509TrustManager sys;
        private final android.net.http.X509TrustManagerExtensions ext;
        SbPin(javax.net.ssl.X509TrustManager sys) { this.sys = sys; this.ext = new android.net.http.X509TrustManagerExtensions(sys); }
        @Override public void checkClientTrusted(java.security.cert.X509Certificate[] c, String a) throws java.security.cert.CertificateException { sys.checkClientTrusted(c, a); }
        @Override public void checkServerTrusted(java.security.cert.X509Certificate[] chain, String authType) throws java.security.cert.CertificateException {
            java.util.List<java.security.cert.X509Certificate> path = ext.checkServerTrusted(chain, authType, SB_HOST);
            if (System.currentTimeMillis() > PIN_UNTIL) return;
            if (path != null) for (java.security.cert.X509Certificate x : path) if (PINS.contains(spki(x))) return;
            throw new java.security.cert.CertificateException("Pin verification failed: " + SB_HOST);
        }
        @Override public java.security.cert.X509Certificate[] getAcceptedIssuers() { return sys.getAcceptedIssuers(); }
    }

    static String spki(java.security.cert.X509Certificate x) {
        try {
            byte[] h = java.security.MessageDigest.getInstance("SHA-256").digest(x.getPublicKey().getEncoded());
            return android.util.Base64.encodeToString(h, android.util.Base64.NO_WRAP);
        } catch (Exception e) { return ""; }
    }

    public static Res http(String method, String url, String ctype, byte[] body, String[][] headers) throws Exception {
        if (Guard.bad) throw new ApiError(0, "APP_TAMPERED");     // 🔒 app không chính thức → không gửi gì lên máy chủ
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        if (url.startsWith(SB + "/") && c instanceof javax.net.ssl.HttpsURLConnection) {     // 🔒 máy chủ tiền → kết nối có ghim
            javax.net.ssl.SSLSocketFactory f = sbSsl();
            if (f != null) ((javax.net.ssl.HttpsURLConnection) c).setSSLSocketFactory(f);
        }
        c.setConnectTimeout(15000);
        c.setReadTimeout(120000);
        c.setRequestMethod(method);
        c.setRequestProperty("Accept", "application/json");
        c.setRequestProperty("User-Agent", ua());
        if (DEV != null && url.startsWith(SB)) c.setRequestProperty("x-cb-dev", DEV);       // chỉ gửi cho Supabase
        if (headers != null) for (String[] h : headers) if (h[1] != null) c.setRequestProperty(h[0], h[1]);
        if (body != null) {
            c.setDoOutput(true);
            if (ctype != null) c.setRequestProperty("Content-Type", ctype);
            c.setFixedLengthStreamingMode(body.length);
            try (OutputStream o = c.getOutputStream()) { o.write(body); }
        }
        Res r = new Res();
        r.code = c.getResponseCode();
        InputStream in = r.code >= 400 ? c.getErrorStream() : c.getInputStream();
        ByteArrayOutputStream bo = new ByteArrayOutputStream();
        if (in != null) {
            byte[] buf = new byte[16384]; int n;
            while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
            in.close();
        }
        r.body = bo.toByteArray();
        r.cookie = c.getHeaderField("Set-Cookie");
        c.disconnect();
        return r;
    }

    private static byte[] js(JSONObject o) { return o.toString().getBytes(StandardCharsets.UTF_8); }

    private static String errorText(Res r) {
        try {
            JSONObject o = new JSONObject(r.text());
            for (String k : new String[]{"error_description", "msg", "message", "error"}) {
                String v = o.optString(k, "");
                if (!v.isEmpty()) return v;
            }
        } catch (Exception ignored) { }
        return Ui.L("Lỗi ", "Error ") + r.code;
    }

    // ---------------- Đăng nhập ----------------
    private static void saveSession(JSONObject o) {
        access = o.optString("access_token", "");
        refresh = o.optString("refresh_token", refresh);
        expiresAt = System.currentTimeMillis() + o.optLong("expires_in", 3600) * 1000L - 60000L;
        JSONObject u = o.optJSONObject("user");
        if (u != null) { uid = u.optString("id", uid); email = u.optString("email", email); }
        prefs.edit().putString("access", encTok(access)).putString("refresh", encTok(refresh)).putString("uid", uid)
                .putString("email", email).putLong("exp", expiresAt).apply();
    }

    public static void logout() {
        access = refresh = uid = email = ""; expiresAt = 0;
        lastProfile = null;
        synchronized (PRE_LOCK) { pre = null; }
        if (prefs != null) prefs.edit().clear().apply();
        if (app != null) Boot.clear(app);
    }

    // ---------------- 13/12a · #131: Bảo mật tài khoản (đổi mật khẩu · thiết bị · tự văng · MFA admin) ----------------
    private static volatile long secOffUntil = 0L;

    public static String accessNow() { return access; }

    /** 13/12a · #131: phiên hiện tại còn sống? 1 còn / 0 đã bị đăng xuất / -1 chưa biết (KHÔNG văng oan). */
    public static int sessionOk() {
        if (!loggedIn() || System.currentTimeMillis() < secOffUntil) return -1;
        try {
            Object v = rpc("my_session_ok", new JSONObject());
            if (Boolean.FALSE.equals(v)) return 0;
            if (Boolean.TRUE.equals(v)) return 1;
            return -1;
        } catch (ApiError e) {
            String m = e.getMessage() == null ? "" : e.getMessage();
            if (m.contains("SESSION_EXPIRED")) return 0;
            if (e.status == 404 || m.contains("my_session_ok") || m.contains("Could not find the function") || m.contains("PGRST202")) {
                secOffUntil = System.currentTimeMillis() + 1_800_000L;
            }
            return -1;
        } catch (Exception e) {
            return -1;
        }
    }

    /** 13/12a · #131: đổi mật khẩu — xác minh mật khẩu cũ (phiên tạm, huỷ ngay) → PUT /auth/v1/user → đăng xuất thiết bị khác → pw_changed. */
    public static void changePassword(String cur, String nw) throws Exception {
        String em = email == null ? "" : email.trim();
        if (em.isEmpty()) throw new ApiError(400, "NO_EMAIL");
        Res vr = http("POST", SB + "/auth/v1/token?grant_type=password", "application/json",
                js(new JSONObject().put("email", em).put("password", cur)), new String[][]{{"apikey", KEY}});
        if (vr.code == 400 || vr.code == 401) throw new ApiError(400, "WRONG_PASSWORD");
        if (vr.code == 429) throw new ApiError(429, "PW_TOO_MANY");
        if (vr.code >= 300) throw new ApiError(vr.code, errorText(vr));
        try {
            String tmp = new JSONObject(vr.text()).optString("access_token", "");
            if (!tmp.isEmpty()) http("POST", SB + "/auth/v1/logout?scope=local", "application/json", new byte[0],
                    new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + tmp}});
        } catch (Exception ignored) { }
        String tok = token();
        Res ur = http("PUT", SB + "/auth/v1/user", "application/json",
                js(new JSONObject().put("password", nw)), new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + tok}});
        if (ur.code >= 300) {
            String ec = "";
            try { ec = new JSONObject(ur.text()).optString("error_code", ""); } catch (Exception ignored) { }
            if ("same_password".equals(ec)) throw new ApiError(ur.code, "SAME_PASSWORD");
            if ("weak_password".equals(ec)) throw new ApiError(ur.code, "WEAK_PASSWORD");
            if ("reauthentication_needed".equals(ec)) throw new ApiError(ur.code, "REAUTH_NEEDED");
            throw new ApiError(ur.code, errorText(ur));
        }
        try {
            http("POST", SB + "/auth/v1/logout?scope=others", "application/json", new byte[0],
                    new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}});
        } catch (Exception ignored) { }
        try { rpc("pw_changed", new JSONObject()); } catch (Exception ignored) { }
    }

    /** 13/12a · #131: đăng xuất mọi thiết bị khác (giữ máy này). */
    public static void logoutOthers() throws Exception {
        Res r = http("POST", SB + "/auth/v1/logout?scope=others", "application/json", new byte[0],
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}});
        if (r.code >= 300 && r.code != 204) throw new ApiError(r.code, errorText(r));
    }

    /** 13/12a · #131: báo máy chủ huỷ riêng phiên này (timeout 4 giây, nuốt mọi lỗi). */
    public static void logoutServer(String tok) {
        if (tok == null || tok.isEmpty() || Guard.bad) return;
        HttpURLConnection c = null;
        try {
            c = (HttpURLConnection) new URL(SB + "/auth/v1/logout?scope=local").openConnection();
            if (c instanceof javax.net.ssl.HttpsURLConnection) {
                javax.net.ssl.SSLSocketFactory f = sbSsl();
                if (f != null) ((javax.net.ssl.HttpsURLConnection) c).setSSLSocketFactory(f);
            }
            c.setConnectTimeout(4000);
            c.setReadTimeout(4000);
            c.setRequestMethod("POST");
            c.setRequestProperty("Accept", "application/json");
            c.setRequestProperty("User-Agent", ua());
            c.setRequestProperty("apikey", KEY);
            c.setRequestProperty("Authorization", "Bearer " + tok);
            c.setDoOutput(true);
            c.setFixedLengthStreamingMode(0);
            try (OutputStream o = c.getOutputStream()) { o.flush(); }
            c.getResponseCode();
        } catch (Exception ignored) {
        } finally {
            if (c != null) try { c.disconnect(); } catch (Exception ignored) { }
        }
    }

    public static JSONArray sessions() throws Exception {
        Object v = rpc("my_sessions", new JSONObject());
        return v instanceof JSONArray ? (JSONArray) v : new JSONArray();
    }

    public static boolean revokeSession(String id) throws Exception {
        return Boolean.TRUE.equals(rpc("my_session_revoke", new JSONObject().put("p_id", id)));
    }

    public static boolean isAdminNow() throws Exception {
        return Boolean.TRUE.equals(rpc("is_admin", new JSONObject()));
    }

    public static String mfaFactor() throws Exception {
        Res r = http("GET", SB + "/auth/v1/user", null, null,
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        JSONArray fs = new JSONObject(r.text()).optJSONArray("factors");
        if (fs != null) {
            for (int i = 0; i < fs.length(); i++) {
                JSONObject f = fs.optJSONObject(i);
                if (f != null && "verified".equals(f.optString("status")) && "totp".equals(f.optString("factor_type"))) {
                    String id = f.optString("id", "");
                    if (!id.isEmpty()) return id;
                }
            }
        }
        return null;
    }

    public static void mfaVerify(String fid, String code) throws Exception {
        String tok = token();
        Res ch = http("POST", SB + "/auth/v1/factors/" + fid + "/challenge", "application/json", js(new JSONObject()),
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + tok}});
        if (ch.code >= 300) throw new ApiError(ch.code, errorText(ch));
        String cid = new JSONObject(ch.text()).optString("id", "");
        Res vr = http("POST", SB + "/auth/v1/factors/" + fid + "/verify", "application/json",
                js(new JSONObject().put("challenge_id", cid).put("code", code)),
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + tok}});
        if (vr.code == 200) { saveSession(new JSONObject(vr.text())); return; }
        if (vr.code == 400 || vr.code == 422) throw new ApiError(400, "MFA_BAD_CODE");
        throw new ApiError(vr.code, errorText(vr));
    }

    public static void login(String mail, String pass) throws Exception {
        JSONObject b = new JSONObject().put("email", mail).put("password", pass);
        Res r = http("POST", SB + "/auth/v1/token?grant_type=password", "application/json", js(b), new String[][]{{"apikey", KEY}});
        if (r.code != 200) throw new ApiError(r.code, errorText(r));
        saveSession(new JSONObject(r.text()));
    }

    /** Đăng ký. Trả về true nếu đăng nhập luôn được, false nếu phải xác nhận email trước. */
    public static boolean signup(String user, String mail, String pass) throws Exception {
        Object ok = rpcAnon("username_available", new JSONObject().put("p_username", user));
        if (Boolean.FALSE.equals(ok)) throw new ApiError(400, "USERNAME_TAKEN");
        JSONObject b = new JSONObject().put("email", mail).put("password", pass)
                .put("data", new JSONObject().put("username", user));
        Res r = http("POST", SB + "/auth/v1/signup?redirect_to=" + URLEncoder.encode(WEB, "UTF-8"), "application/json", js(b), new String[][]{{"apikey", KEY}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        JSONObject o = new JSONObject(r.text());
        if (o.has("access_token")) { saveSession(o); return true; }
        return false;
    }

    public static void recover(String mail) throws Exception {
        Res r = http("POST", SB + "/auth/v1/recover?redirect_to=" + URLEncoder.encode(WEB, "UTF-8"), "application/json",
                js(new JSONObject().put("email", mail)), new String[][]{{"apikey", KEY}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
    }

    /** Lấy mã truy cập còn hạn (tự làm mới khi sắp hết). */
    public static synchronized String token() throws Exception {
        if (!access.isEmpty() && System.currentTimeMillis() < expiresAt) return access;
        if (refresh.isEmpty()) throw new ApiError(401, "NOT_LOGGED_IN");
        Res r = http("POST", SB + "/auth/v1/token?grant_type=refresh_token", "application/json",
                js(new JSONObject().put("refresh_token", refresh)), new String[][]{{"apikey", KEY}});
        if (r.code != 200) {
            if (r.code == 400 || r.code == 401) { logout(); throw new ApiError(401, "SESSION_EXPIRED"); }
            throw new ApiError(r.code, errorText(r));
        }
        saveSession(new JSONObject(r.text()));
        return access;
    }

    // ---------------- 02/01 · #169 + #178: « Tiếp tục với Google » trên app Android ----------------
    private static final String GG_PREFS = "cb_gg";
    private static final long GG_MAX_AGE = 15L * 60_000L;

    /** Tạo cặp khoá PKCE (goc lưu máy, gửi c = sha256(goc)) + state s dùng 1 lần, lưu ở kho riêng cb_gg. Trả về {c, s}. */
    static String[] ggMoi() {
        byte[] gb = new byte[48], sb = new byte[16];
        java.security.SecureRandom sr = new java.security.SecureRandom();
        sr.nextBytes(gb);
        sr.nextBytes(sb);
        int flags = android.util.Base64.URL_SAFE | android.util.Base64.NO_PADDING | android.util.Base64.NO_WRAP;
        String goc = android.util.Base64.encodeToString(gb, flags);
        String s = android.util.Base64.encodeToString(sb, flags);
        String c;
        try {
            byte[] h = java.security.MessageDigest.getInstance("SHA-256").digest(goc.getBytes(StandardCharsets.UTF_8));
            c = android.util.Base64.encodeToString(h, flags);
        } catch (java.security.NoSuchAlgorithmException e) {
            throw new RuntimeException(e);
        }
        app.getSharedPreferences(GG_PREFS, Context.MODE_PRIVATE).edit()
                .putString("goc", goc).putString("s", s).putLong("t", System.currentTimeMillis()).commit();
        return new String[]{c, s};
    }

    /** Kiểm mã code (64 ký tự hex) và state s (so bằng MessageDigest.isEqual) còn trong 15 phút. */
    static boolean ggHop(String code, String s) {
        if (app == null || code == null || s == null || !code.matches("^[0-9a-f]{64}$")) return false;
        SharedPreferences gp = app.getSharedPreferences(GG_PREFS, Context.MODE_PRIVATE);
        String savedS = gp.getString("s", "");
        String savedG = gp.getString("goc", "");
        long age = System.currentTimeMillis() - gp.getLong("t", 0L);
        if (savedS.isEmpty() || savedG.isEmpty() || age < 0L || age > GG_MAX_AGE) return false;
        return java.security.MessageDigest.isEqual(
                s.getBytes(StandardCharsets.UTF_8), savedS.getBytes(StandardCharsets.UTF_8));
    }

    /** Đổi mã một lần từ trình duyệt sang phiên đăng nhập (xoá bản lưu trước khi gọi mạng). */
    static void ggVao(String code) throws Exception {
        if (app == null) throw new ApiError(400, "APP_MA_SAI");
        SharedPreferences gp = app.getSharedPreferences(GG_PREFS, Context.MODE_PRIVATE);
        String goc = gp.getString("goc", "");
        gp.edit().clear().commit();
        if (goc.isEmpty() || code == null || !code.matches("^[0-9a-f]{64}$")) throw new ApiError(400, "APP_MA_SAI");
        Object res = rpcAnon("app_vao_lay", new JSONObject().put("p_ma", code).put("p_goc", goc));
        String rt = (res instanceof JSONObject && !((JSONObject) res).isNull("rt")) ? ((JSONObject) res).optString("rt", "") : "";
        if (rt.isEmpty()) throw new ApiError(400, "APP_MA_SAI");
        Res r = http("POST", SB + "/auth/v1/token?grant_type=refresh_token", "application/json",
                js(new JSONObject().put("refresh_token", rt)), new String[][]{{"apikey", KEY}});
        if (r.code != 200) {
            if (r.code == 400 || r.code == 401) throw new ApiError(400, "APP_MA_SAI");
            throw new ApiError(r.code, errorText(r));
        }
        saveSession(new JSONObject(r.text()));
    }

    /** Công tắc đăng nhập Google (chưa đăng nhập): bật khi signup_v là số >= 127 và google_login không phải false. */
    static boolean ggBat() throws Exception {
        Object o = getPublic("settings?id=eq.1&select=g:data->google_login,v:data->signup_v");
        JSONObject row = o instanceof JSONArray
                ? (((JSONArray) o).length() > 0 ? ((JSONArray) o).optJSONObject(0) : null)
                : (o instanceof JSONObject ? (JSONObject) o : null);
        if (row == null) return false;
        Object v = row.opt("v");
        double vn = v instanceof Number ? ((Number) v).doubleValue() : -1;
        Object g = row.opt("g");
        return vn >= 127 && !Boolean.FALSE.equals(g);
    }

    // ---------------- Dữ liệu (REST + RPC) ----------------
    public static Object get(String path) throws Exception {
        Res r = http("GET", SB + "/rest/v1/" + path, null, null,
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}});
        if (r.code == 401) { expiresAt = 0; r = http("GET", SB + "/rest/v1/" + path, null, null, new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}}); }
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        String t = r.text().trim();
        return t.startsWith("[") ? new JSONArray(t) : new JSONObject(t);
    }

    /** Đọc bảng công khai khi chưa đăng nhập (chỉ gửi apikey, không gửi Authorization). */
    public static Object getPublic(String path) throws Exception {
        Res r = http("GET", SB + "/rest/v1/" + path, null, null, new String[][]{{"apikey", KEY}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        String t = r.text().trim();
        return t.startsWith("[") ? new JSONArray(t) : new JSONObject(t);
    }

    public static Object rpc(String fn, JSONObject args) throws Exception {
        Res r = http("POST", SB + "/rest/v1/rpc/" + fn, "application/json", js(args),
                new String[][]{{"apikey", KEY}, {"Authorization", "Bearer " + token()}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return parse(r.text());
    }

    /** Gọi API trên web (Vercel, VD /api/play-topup) kèm mã đăng nhập. Máy chủ trả lỗi → ApiError chứa mã lỗi (VD PLAY_NOT_READY). */
    public static JSONObject webPost(String path, JSONObject body) throws Exception {
        Res r = http("POST", WEB + path, "application/json", js(body), new String[][]{{"Authorization", "Bearer " + token()}});
        if (r.code == 401) { expiresAt = 0; r = http("POST", WEB + path, "application/json", js(body), new String[][]{{"Authorization", "Bearer " + token()}}); }
        String t = r.text().trim();
        JSONObject o;
        try { o = new JSONObject(t.isEmpty() ? "{}" : t); } catch (Exception e) { o = new JSONObject(); }
        if (r.code >= 300) throw new ApiError(r.code, o.optString("error", Ui.L("Lỗi ", "Error ") + r.code));
        return o;
    }

    public static Object rpcAnon(String fn, JSONObject args) throws Exception {
        Res r = http("POST", SB + "/rest/v1/rpc/" + fn, "application/json", js(args), new String[][]{{"apikey", KEY}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return parse(r.text());
    }

    private static Object parse(String t) throws Exception {
        t = t.trim();
        if (t.isEmpty() || t.equals("null")) return null;
        if (t.startsWith("{")) return new JSONObject(t);
        if (t.startsWith("[")) return new JSONArray(t);
        if (t.equals("true")) return Boolean.TRUE;
        if (t.equals("false")) return Boolean.FALSE;
        if (t.startsWith("\"")) return new JSONArray("[" + t + "]").getString(0);
        try { return Double.parseDouble(t); } catch (Exception e) { return t; }
    }

    /** 12/12a (VTX2 · 2.7) · hồ sơ đọc gần nhất — màn điều khiển hiện số dư từ đây, KHÔNG gọi API thêm. null = chưa đọc lần nào. */
    static volatile JSONObject lastProfile = null;

    public static JSONObject profile() throws Exception {
        JSONArray a = (JSONArray) get("profiles?id=eq." + uid + "&select=username,email,balance,ctv_status,ctv_discount,locked,role");
        JSONObject p = a.length() > 0 ? a.getJSONObject(0) : new JSONObject();
        if (a.length() > 0) lastProfile = p;
        return p;
    }

    static JSONArray phonesOwn() throws Exception {
        return (JSONArray) get("cloud_phones?user_id=eq." + uid + "&status=in.(active,pending,expired,error)&order=created_at.asc&select=*");
    }

    static JSONArray phonesShared() {
        try {
            Object sh = rpc("cp_shared_with_me", new JSONObject());
            return sh instanceof JSONArray ? (JSONArray) sh : new JSONArray();
        } catch (Exception ignored) {        // máy chủ chưa chạy SQL v9 → bỏ qua
            return new JSONArray();
        }
    }

    private static void appendShared(JSONArray own, JSONArray shared) {
        if (own == null || shared == null) return;
        for (int i = 0; i < shared.length(); i++) {
            JSONObject it = shared.optJSONObject(i);
            if (it != null) own.put(it);
        }
    }

    /** Máy của tôi + máy người khác chia sẻ cho tôi (có "shared": true, "owner_name", "share_id"). */
    public static JSONArray phones() throws Exception {
        JSONArray own = phonesOwn();
        appendShared(own, phonesShared());
        return own;
    }

    public static JSONObject pricing() throws Exception {
        JSONArray a = (JSONArray) get("cloudphone_pricing?id=eq.1&select=*");
        return a.length() > 0 ? a.getJSONObject(0) : new JSONObject();
    }

    public static JSONObject status() {
        try { Object o = rpc("cloudphone_status", new JSONObject()); return o instanceof JSONObject ? (JSONObject) o : new JSONObject(); }
        catch (Exception e) { return new JSONObject(); }
    }

    private static final Object PRE_LOCK = new Object();
    private static Future<Object[]> pre;
    private static long preAt;

    private static <T> T await(Future<T> f) throws Exception {
        try {
            return f.get();
        } catch (ExecutionException e) {
            Throwable c = e.getCause();
            if (c instanceof Exception) throw (Exception) c;
            if (c instanceof Error) throw (Error) c;
            throw e;
        }
    }

    /** Tải song song toàn bộ dữ liệu chính cho MainActivity.refresh(). */
    public static Object[] loadMain() throws Exception {
        long t0 = SystemClock.elapsedRealtime();
        token();
        Future<Void> fSite = !siteOk ? FAST.submit((Callable<Void>) () -> { siteOnce(); return null; }) : null;
        Future<JSONObject> fProf = FAST.submit((Callable<JSONObject>) Api::profile);
        Future<JSONObject> fPrice = FAST.submit((Callable<JSONObject>) Api::pricing);
        Future<JSONObject> fStat = FAST.submit((Callable<JSONObject>) Api::status);
        Future<JSONArray> fOwn = FAST.submit((Callable<JSONArray>) Api::phonesOwn);
        Future<JSONArray> fSh = FAST.submit((Callable<JSONArray>) Api::phonesShared);
        if (fSite != null) await(fSite);
        JSONObject prof = await(fProf);
        JSONObject price = await(fPrice);
        JSONObject status = await(fStat);
        JSONArray own = await(fOwn);
        JSONArray shared = await(fSh);
        appendShared(own, shared);
        long ms = SystemClock.elapsedRealtime() - t0;
        android.util.Log.i("CloudBlueBoot", "main " + ms + " ms");
        return new Object[]{new JSONObject[]{prof, price, status}, own};
    }

    public static void prefetch() {
        if (!loggedIn() || Guard.bad) return;
        long now = SystemClock.elapsedRealtime();
        synchronized (PRE_LOCK) {
            if (pre != null && now - preAt < 8000L) return;
            preAt = now;
            pre = FAST.submit((Callable<Object[]>) Api::loadMain);
        }
    }

    static Object[] takePrefetch() throws Exception {
        Future<Object[]> f;
        long age;
        synchronized (PRE_LOCK) {
            f = pre;
            pre = null;
            age = SystemClock.elapsedRealtime() - preAt;
        }
        if (f == null || age > 8000L) return null;
        return await(f);
    }

    // ---------------- Máy chủ điện thoại (cpapi) ----------------
    public static JSONObject cp(String method, String path, JSONObject body) throws Exception {
        Res r = http(method, CPAPI + "/" + path, "application/json", body == null ? null : js(body),
                new String[][]{{"Authorization", "Bearer " + token()}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        String t = r.text().trim();
        return t.startsWith("{") ? new JSONObject(t) : new JSONObject();
    }

    public static byte[] cpBytes(String path) throws Exception {
        Res r = http("GET", CPAPI + "/" + path, null, null, new String[][]{{"Authorization", "Bearer " + token()}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return r.body;
    }

    public static JSONObject cpUpload(String path, byte[] chunk) throws Exception {
        Res r = http("POST", CPAPI + "/" + path, "application/octet-stream", chunk, new String[][]{{"Authorization", "Bearer " + token()}});
        JSONObject o;
        try { o = new JSONObject(r.text()); } catch (Exception e) { o = new JSONObject(); }
        if (r.code == 409 && o.has("size")) return o;
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return o;
    }

    // ---------------- cpapi trên máy chủ đang giữ máy (stream.api của cloudphone_endpoint) ----------------
    /** Gốc cpapi: base = stream.api (VD https://phone.cloudblue.vn); rỗng / không phải https → máy chủ mặc định. */
    public static String cpRoot(String base) {
        String b = base == null ? "" : base.trim();
        if (!b.startsWith("https://")) b = PHONE;
        while (b.endsWith("/")) b = b.substring(0, b.length() - 1);
        return b.endsWith("/cpapi") ? b : b + "/cpapi";
    }

    // ---- đường THẲNG tới máy chủ cho công cụ máy (cùng cổng TLS với phát hình, ghim chứng chỉ) — không cần tên miền / Cloudflare ----
    private static final java.util.Map<String, JSONObject> DIRECT = new java.util.concurrent.ConcurrentHashMap<>();
    private static final java.util.Map<String, String> GOOD = new java.util.concurrent.ConcurrentHashMap<>();

    /** Màn điều khiển gọi khi đọc cloudphone_endpoint: base = stream.api, st = stream {direct:[{host,port,lan}], cert}. */
    public static void direct(String base, JSONObject st) {
        if (st != null && st.optString("cert", "").replace(":", "").length() >= 32) DIRECT.put(base == null ? "" : base, st);
    }

    private static final class RouteDown extends java.io.IOException { RouteDown(Exception e) { super(e); } }

    /** Chỉ nhận đúng chứng chỉ có SHA-256 (DER) = stream.cert (máy chủ tự ký). */
    private static final class Pin implements javax.net.ssl.X509TrustManager {
        private final String want;
        Pin(String hex) { want = hex.trim().toLowerCase(java.util.Locale.ROOT).replace(":", ""); }
        @Override public void checkClientTrusted(java.security.cert.X509Certificate[] c, String a) throws java.security.cert.CertificateException {
            throw new java.security.cert.CertificateException("no client certs");
        }
        @Override public void checkServerTrusted(java.security.cert.X509Certificate[] c, String a) throws java.security.cert.CertificateException {
            if (c == null || c.length == 0) throw new java.security.cert.CertificateException("no server cert");
            try {
                byte[] d = java.security.MessageDigest.getInstance("SHA-256").digest(c[0].getEncoded());
                StringBuilder sb = new StringBuilder();
                for (byte x : d) sb.append(String.format(java.util.Locale.ROOT, "%02x", x));
                if (!sb.toString().equals(want)) throw new java.security.cert.CertificateException("wrong server cert");
            } catch (java.security.NoSuchAlgorithmException e) { throw new java.security.cert.CertificateException(e); }
        }
        @Override public java.security.cert.X509Certificate[] getAcceptedIssuers() { return new java.security.cert.X509Certificate[0]; }
    }

    private static Res pinned(String url, String cert, int connectMs, String method, String ctype, byte[] body, String[][] headers) throws Exception {
        if (Guard.bad) throw new ApiError(0, "APP_TAMPERED");
        javax.net.ssl.HttpsURLConnection c = (javax.net.ssl.HttpsURLConnection) new URL(url).openConnection();
        javax.net.ssl.SSLContext ctx = javax.net.ssl.SSLContext.getInstance("TLS");
        ctx.init(null, new javax.net.ssl.TrustManager[]{new Pin(cert)}, null);
        c.setSSLSocketFactory(ctx.getSocketFactory());
        c.setHostnameVerifier((h, s) -> true);           // đã ghim đúng chứng chỉ bằng SHA-256 → không cần tên miền
        c.setConnectTimeout(connectMs);
        c.setReadTimeout(300000);
        c.setRequestMethod(method);
        c.setRequestProperty("Accept", "application/json");
        c.setRequestProperty("Connection", "close");
        c.setRequestProperty("User-Agent", ua());
        if (headers != null) for (String[] h : headers) if (h[1] != null) c.setRequestProperty(h[0], h[1]);
        if (body != null) {
            c.setDoOutput(true);
            if (ctype != null) c.setRequestProperty("Content-Type", ctype);
            c.setFixedLengthStreamingMode(body.length);
        }
        try { c.connect(); } catch (java.io.IOException e) { c.disconnect(); throw new RouteDown(e); }   // chưa gửi gì → thử đường khác được
        try {
            if (body != null) try (OutputStream o = c.getOutputStream()) { o.write(body); }
            Res r = new Res();
            r.code = c.getResponseCode();
            InputStream in = r.code >= 400 ? c.getErrorStream() : c.getInputStream();
            ByteArrayOutputStream bo = new ByteArrayOutputStream();
            if (in != null) {
                byte[] buf = new byte[16384]; int n;
                while ((n = in.read(buf)) > 0) bo.write(buf, 0, n);
                in.close();
            }
            r.body = bo.toByteArray();
            return r;
        } finally { c.disconnect(); }
    }

    /** Gọi cpapi: thử đường thẳng (mạng nhà trước, rồi IP ngoài) → không được mới qua tên miền của máy chủ. */
    private static Res cpHttp(String base, String method, String path, String ctype, byte[] body) throws Exception {
        String[][] h = {{"Authorization", "Bearer " + token()}};
        String key = base == null ? "" : base;
        JSONObject st = DIRECT.get(key);
        if (st != null) {
            JSONArray d = st.optJSONArray("direct");
            java.util.List<JSONObject> rs = new java.util.ArrayList<>();
            if (d != null) for (int i = 0; i < d.length(); i++) { JSONObject x = d.optJSONObject(i); if (x != null && !x.optString("host").isEmpty()) rs.add(x); }
            java.util.Collections.sort(rs, (a, b) -> {
                String g = GOOD.get(key);
                int ga = (a.optString("host") + ":" + a.optInt("port")).equals(g) ? 0 : 1, gb = (b.optString("host") + ":" + b.optInt("port")).equals(g) ? 0 : 1;
                if (ga != gb) return ga - gb;
                return (a.optBoolean("lan") ? 0 : 1) - (b.optBoolean("lan") ? 0 : 1);
            });
            for (JSONObject x : rs) {
                String hp = x.optString("host") + ":" + x.optInt("port");
                try {
                    Res r = pinned("https://" + hp + "/cpapi/" + path, st.optString("cert"), x.optBoolean("lan") ? 900 : 4000, method, ctype, body, h);
                    GOOD.put(key, hp);
                    return r;
                } catch (RouteDown e) { /* đường này chưa nối được → thử đường sau */ }
            }
        }
        return http(method, cpRoot(base) + "/" + path, ctype, body, h);
    }

    public static JSONObject cpAt(String base, String method, String path, JSONObject body) throws Exception {
        Res r = cpHttp(base, method, path, "application/json", body == null ? null : js(body));
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        String t = r.text().trim();
        return t.startsWith("{") ? new JSONObject(t) : new JSONObject();
    }

    public static byte[] cpBytesAt(String base, String path) throws Exception {
        Res r = cpHttp(base, "GET", path, null, null);
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return r.body;
    }

    public static JSONObject cpUploadAt(String base, String path, byte[] chunk) throws Exception {
        Res r = cpHttp(base, "POST", path, "application/octet-stream", chunk);
        JSONObject o;
        try { o = new JSONObject(r.text()); } catch (Exception e) { o = new JSONObject(); }
        if (r.code == 409 && o.has("size")) return o;
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return o;
    }

    /** Mở phiên điều khiển: lấy cookie cho trình phát hình. */
    public static String cpSession() throws Exception {
        Res r = http("POST", CPAPI + "/session", "application/json", "{}".getBytes(StandardCharsets.UTF_8),
                new String[][]{{"Authorization", "Bearer " + token()}});
        if (r.code >= 300) throw new ApiError(r.code, errorText(r));
        return r.cookie;
    }

    /** Lỗi do CHỨNG CHỈ (bị chặn / sửa giữa đường, chứng chỉ lạ, sai giờ máy) — không tính lỗi mạng chập chờn thông thường. */
    private static boolean certProblem(Throwable e) {
        int n = 0;
        for (Throwable t = e; t != null && n < 8; t = t.getCause(), n++) {
            if (t instanceof java.security.cert.CertificateException || t instanceof java.security.cert.CertPathValidatorException
                    || t instanceof javax.net.ssl.SSLPeerUnverifiedException) return true;
            String s = t.getMessage();
            if (s != null && (s.contains("Pin verification failed") || s.contains("Trust anchor") || s.contains("CertPathValidator"))) return true;
        }
        return false;
    }

    // ---------------- Lỗi dễ hiểu ----------------
    public static String friendly(Exception e) {
        String m = e.getMessage() == null ? "" : e.getMessage();
        if (m.contains("APP_OUTDATED")) {
            outdated = true;
            Runnable r = onOutdated;
            if (r != null) MAIN.post(r);
            return Ui.L("Bản app này đã cũ — phải cập nhật bản mới nhất mới dùng tiếp được.", "This app version is outdated — update to the latest version to continue.");
        }
        if (m.contains("APP_TAMPERED"))
            return Ui.L("⛔ App này đã bị sửa, không phải bản chính thức. Gỡ ra rồi tải bản chính thức tại " + webHost() + ".",
                        "⛔ This app has been modified. Uninstall it and get the official app from " + webHost() + ".");
        // 🔒 1.115 ghim chứng chỉ (res/xml/network_security_config.xml): có app chặn / sửa dữ liệu mạng → kết nối bị từ chối
        if (certProblem(e))
            return Ui.L("🔒 Kết nối không an toàn nên app đã chặn: có app đang chặn / sửa dữ liệu mạng (VPN lọc HTTPS, app bắt gói tin, chứng chỉ lạ) hoặc giờ trên máy bị sai. Tắt app đó / chỉnh lại giờ rồi thử lại.",
                        "🔒 Insecure connection blocked: an app is intercepting your traffic (HTTPS-filtering VPN, packet capture, unknown certificate) or your clock is wrong. Turn it off / fix the time and try again.");
        if (e instanceof java.net.UnknownHostException || e instanceof java.net.ConnectException)
            return Ui.L("Không có kết nối mạng.", "No internet connection.");
        if (e instanceof java.net.SocketTimeoutException) return Ui.L("Mạng chậm, thử lại.", "Network timeout, try again.");
        // v35: máy chủ viết sẵn câu dễ hiểu rồi mới tới (MÃ_LỖI) → tiếng Việt hiện đúng câu đó (số tiền / số lần luôn khớp cài đặt của admin)
        java.util.regex.Matcher sm = java.util.regex.Pattern.compile("^(.{12,}?)\\s*\\(([A-Z][A-Z0-9]*_[A-Z0-9_]+)\\)\\s*$", java.util.regex.Pattern.DOTALL).matcher(m.trim());
        if (sm.find() && Ui.vi()) return sm.group(1).trim();
        // 28/11 · SQL v70 📱 máy thật: "REAL_…: câu tiếng Việt" → tiếng Việt hiện đúng câu máy chủ (có tên mẫu máy); English lấy bảng dưới
        java.util.regex.Matcher rm = java.util.regex.Pattern.compile("^REAL_[A-Z_]+:\\s*(.{6,})$", java.util.regex.Pattern.DOTALL).matcher(m.trim());
        if (rm.find() && Ui.vi()) return rm.group(1).trim();
        String[][] map = {
                // 16/11c: hệ thống tạm ngừng (Supabase vượt hạn mức → 402) — báo bảo trì, không hiện câu tiếng Anh của Supabase
                {"Service for this project is restricted", "⚠️ Hệ thống đang bảo trì nên tạm thời chưa đăng nhập / tải dữ liệu được. Vui lòng thử lại sau ít phút.", "⚠️ The system is under maintenance, so signing in and loading data are paused. Please try again in a few minutes."},
                // 🎁 ưu đãi · 🎬 Kiếm tiền · 🔁 thử lại đổi Android (SQL v35 + doi-android-1511) — bản tiếng Anh; tiếng Việt lấy câu của máy chủ ở trên
                {"FREE_NEED_TOPUP", "Dùng thử miễn phí dành cho tài khoản đã nạp tiền đủ mức — nạp xong quay lại nhận máy nhé.", "Free trials are for accounts that have topped up enough — top up, then come back."},
                {"PROMO_DAY_LIMIT", "Hôm nay bạn đã dùng đủ số mã giảm giá cho phép — mai dùng tiếp nhé.", "You've used today's maximum number of discount codes — try again tomorrow."},
                {"CREATOR_OFF", "Chương trình Kiếm tiền đang tạm tắt.", "The Earn program is paused."},
                {"CREATOR_BAD_URL", "Link video không đúng — dán link đầy đủ bắt đầu bằng https://", "That doesn't look like a video link — paste the full https:// link."},
                {"CREATOR_PLATFORM", "Nền tảng này chưa được nhận.", "This platform isn't accepted."},
                {"CREATOR_DUP_MINE", "Video này bạn đã gửi rồi — bấm \"Báo view mới\" ở danh sách video.", "You've already submitted this video — use \"Report views\" in your list."},
                {"CREATOR_DUP", "Video này đã có tài khoản khác gửi.", "Another account has already submitted this video."},
                {"CREATOR_DAY_LIMIT", "Hôm nay bạn đã gửi đủ số video — mai gửi tiếp nhé.", "You've reached today's submission limit — try again tomorrow."},
                {"CREATOR_PENDING_LIMIT", "Bạn đang có nhiều video chờ duyệt — đợi admin duyệt rồi gửi tiếp.", "You have too many videos pending review — wait for approval first."},
                {"CREATOR_NOT_FOUND", "Không tìm thấy video.", "Video not found."},
                {"CREATOR_REJECTED", "Video này đã bị từ chối.", "This video was rejected."},
                {"CREATOR_BAD_VIEWS", "Số view không hợp lệ.", "Invalid view count."},
                {"CREATOR_WAIT", "Mỗi video báo view mới tối đa 12 giờ / lần — thử lại sau nhé.", "You can report new views once every 12 hours per video."},
                {"SWITCH_NOT_STUCK", "Máy này không ở trạng thái lỗi đổi Android — tải lại để xem.", "This phone isn't stuck on an Android switch — refresh to check."},
                {"SWITCH_EXPIRED", "Máy đã hết hạn nên không tạo lại được — nhắn shop nếu cần hỗ trợ.", "This phone has expired, so it can't be recreated — contact support."},
                {"SWITCH_RETRY_LIMIT", "Bạn đã bấm thử lại nhiều lần — admin sẽ xử lý máy này.", "You've retried several times — an admin will handle this phone."},
                {"SWITCH_WAIT", "Vừa thử xong — đợi 2 phút rồi bấm lại nhé.", "Just retried — wait 2 minutes and try again."},
                // 28/11 · 📱 máy thật (SQL v70) — bản tiếng Anh (tiếng Việt lấy câu máy chủ ở trên)
                {"REAL_OUT", "Mẫu máy này vừa hết máy — chọn mẫu khác hoặc quay lại sau ít phút.", "This model just sold out — pick another or come back in a few minutes."},
                {"REAL_NO_PRICE", "Mẫu máy này chưa mở bán.", "This model isn't for sale yet."},
                {"REAL_OFF", "Tạm ngừng cho thuê máy thật — quay lại sau.", "Real phone rental is paused — come back later."},
                {"REAL_NO_MODEL", "Không có mẫu máy này.", "This model doesn't exist."},
                {"REAL_NOT_REAL", "Đây là ĐT đám mây — gia hạn bằng nút Gia hạn thường.", "This is a cloud phone — use the normal Renew button."},
                {"REAL_RENEW", "Máy thật gia hạn bằng nút Gia hạn của máy thật.", "Renew real phones with their own Renew button."},
                {"REAL_NO_SWITCH", "Máy thật không đổi Android / đổi máy chủ được.", "Real phones can't switch Android / server."},
                {"REAL_NO_UPGRADE", "Máy thật không nâng RAM / CPU được.", "Real phones can't be upgraded."},
                {"REAL_NO_DISK", "Máy thật không thêm bộ nhớ được.", "Real phones can't add storage."},
                {"REAL_ONLY_ORDER", "Máy thật chỉ thuê ở mục Thuê máy thật.", "Real phones can only be rented from the Real phone section."},
                {"realphone_", "Tính năng thuê máy thật đang cập nhật — thử lại sau ít phút.", "Real phone rental is being updated — try again in a few minutes."},
                {"cloudphone_switch_retry", "Máy chủ chưa bật nút thử lại — nhắn shop để được tạo lại máy.", "Retry isn't enabled on the server yet — contact support."},
                // ▶️ nạp qua Google Play (bản CH Play, api/play-topup) — đặt TRƯỚC "TOO_MANY" / "LOCKED"
                {"PLAY_OTHER_ACCOUNT", "Giao dịch này được mua khi đăng nhập tài khoản CloudBlue khác — đăng nhập lại đúng tài khoản đó để nhận tiền.", "This payment was made while signed in to another CloudBlue account — sign in to that account to receive it."},
                {"PLAY_NOT_READY", "Nạp qua Google Play đang bảo trì. Tiền của bạn vẫn an toàn — app tự gửi lại sau, KHÔNG cần mua lại.", "Google Play top-up is under maintenance. Your money is safe — the app retries automatically, don't buy again."},
                {"PLAY_TOKEN_INVALID", "Google không xác nhận giao dịch này.", "Google couldn't confirm this payment."},
                {"PLAY_UNKNOWN_PRODUCT", "Gói nạp không hợp lệ.", "Unknown top-up pack."},
                {"PLAY_TOO_MANY", "Gửi quá nhiều lần — đợi vài phút rồi mở lại app.", "Too many attempts — wait a few minutes and reopen the app."},
                {"PLAY_API_ERROR", "Đã thanh toán nhưng máy chủ chưa xác nhận được với Google — app tự thử lại, KHÔNG cần mua lại.", "Paid, but the server couldn't confirm with Google yet — the app retries automatically, don't buy again."},
                {"PLAY_SERVER_ERROR", "Đã thanh toán nhưng máy chủ chưa xác nhận được với Google — app tự thử lại, KHÔNG cần mua lại.", "Paid, but the server couldn't confirm with Google yet — the app retries automatically, don't buy again."},
                {"PLAY_FREE_NO_SHARE", "Máy dùng thử nhận từ app CH Play không chia sẻ / chuyển nhượng được.", "Trial phones from the Google Play app can't be shared or transferred."},
                {"PLAY_NO_SHARE", "Bản app CH Play đang thử nghiệm chưa hỗ trợ chia sẻ / chuyển nhượng máy — dùng app tải từ web cloudblue.vn nếu cần.", "Sharing / transferring phones isn't available in the Google Play test app yet."},
                // 🎡 vòng quay may mắn (SQL v34c)
                // ⚡ phát mã nhanh tay (SQL v38) — tiếng Việt lấy câu của máy chủ ở trên
                {"DROP_OUT", "Đã phát hết mã đợt này — chờ đợt sau nhé!", "All codes in this drop are gone — catch the next one!"},
                {"DROP_SOON", "Chưa tới giờ phát mã — chờ chút nhé.", "The drop hasn't opened yet — hang on."},
                {"DROP_ENDED", "Đợt phát mã đã kết thúc.", "This code drop has ended."},
                {"DROP_NONE", "Đợt phát mã này không còn nữa.", "This code drop no longer exists."},
                {"DROP_NEED_TOPUP", "Mã này dành cho tài khoản đã nạp tiền — nạp rồi quay lại nhận nhé.", "This code is for accounts that have topped up — top up, then come back."},
                {"DROP_NEW_ACCOUNT", "Mã này dành cho tài khoản tạo trước lúc phát mã.", "This code is for accounts created before the drop started."},
                {"DROP_SAME_DEVICE", "Máy này đã nhận mã đợt này bằng tài khoản khác — mỗi máy 1 mã.", "This device already claimed a code from this drop with another account."},
                {"SWITCH_OLD_PENDING", "Máy cũ của lần đổi Android trước chưa xoá xong — đợi xong rồi đổi tiếp nhé.", "Your previous Android switch is still deleting the old phone — wait, then switch again."},
                {"SWITCH_NEW_PENDING", "Máy mới của lần đổi Android trước đang tạo — đợi xong rồi đổi tiếp nhé.", "Your previous Android switch is still creating the new phone — wait, then switch again."},
                {"PROMO_NOT_YOURS", "Mã này là mã riêng của tài khoản khác — chỉ tài khoản được tặng mới dùng được.", "This code belongs to another account — only that account can use it."},
                {"WHEEL_NO_SPIN", "Bạn đã hết lượt quay — nạp thêm để nhận lượt mới.", "You have no spins left — top up to earn more."},
                {"WHEEL_NOT_STARTED", "Vòng quay chưa bắt đầu.", "The lucky wheel hasn't started yet."},
                {"WHEEL_ENDED", "Chương trình vòng quay đã kết thúc.", "The lucky-wheel event has ended."},
                {"WHEEL_OFF", "Vòng quay đang tạm tắt.", "The lucky wheel is currently off."},
                {"WHEEL_EMPTY", "Vòng quay đã hết giải.", "All wheel prizes are gone."},
                {"WHEEL_NO_BUY", "Hiện không bán thêm lượt quay.", "Extra spins aren't on sale right now."},
                {"WHEEL_PRICE_CHANGED", "Giá quay thêm vừa thay đổi — xem lại giá rồi bấm lại.", "The extra-spin price just changed — check it and try again."},
                {"WHEEL_NEED_TOPUP", "Nạp từ 100.000đ trong chương trình để được quay thêm.", "Top up 100,000đ during the event to buy extra spins."},
                {"WHEEL_BUY_LIMIT", "Hôm nay bạn đã mua đủ số lượt quay thêm — mai quay tiếp nhé.", "You've reached today's extra-spin limit — come back tomorrow."},
                {"WHEEL_DAY_MAX", "Hôm nay bạn đã quay đủ số lượt miễn phí tối đa — mai quay tiếp, lượt còn lại vẫn giữ nguyên.", "You've used today's free spins — come back tomorrow, your remaining spins are kept."},
                {"WHEEL_TERMS_CHANGED", "Điều kiện mua lượt / vé vừa đổi — xem lại rồi bấm lại.", "The spin / ticket terms just changed — check them and try again."},
                {"WHEEL_NO_LUCKY", "Hiện không bán vé may mắn.", "Lucky tickets aren't on sale right now."},
                // 11/12d · 🧪 gói test Cloud Phone (SQL v94)
                {"TEST_OFF", "Gói test đã tắt.", "The test plan is no longer available."},
                {"TEST_USED", "Bạn đã dùng hết lượt mua gói test.", "You have used up your test plan purchases."},
                {"TEST_BAD", "Gói test chưa cài đặt đúng — vui lòng báo admin.", "The test plan isn't set up correctly — please contact support."},
                {"cloudphone_order_test", "Gói test chưa sẵn sàng — vui lòng thử lại sau.", "The test plan isn't ready yet — try again later."},
                // mã tặng máy (SQL v23) — đặt TRƯỚC "TOO_MANY" để PROMO_TOO_MANY không bị hiểu nhầm
                {"PROMO_TOO_MANY", "Bạn nhập sai mã quá nhiều lần — thử lại sau 10 phút.", "Too many wrong codes — try again in 10 minutes."},
                {"PROMO_INVALID", "Mã không đúng hoặc đã bị tắt.", "Wrong or disabled code."},
                {"PROMO_EXPIRED", "Mã đã hết hạn.", "This code has expired."},
                {"PROMO_NOT_STARTED", "Mã chưa đến ngày sử dụng.", "This code isn't active yet."},
                {"PROMO_USED_UP", "Mã này đã được dùng rồi.", "This code has already been used."},
                {"PROMO_IS_DISCOUNT", !SHOP ? "Đây là mã giảm giá, không dùng để nhận máy được." : "Đây là mã giảm giá — nhập ở ô \"🏷️ Mã giảm giá\" khi thuê / gia hạn / nâng cấp máy.", !SHOP ? "This is a discount code — it can't be used to get a phone." : "This is a discount code — enter it in the \"🏷️ Discount code\" box when you rent, renew or upgrade."},
                {"PROMO_EMPTY", "Hãy nhập mã.", "Enter a code."},
                {"PROMO_USER_LIMIT", "Bạn đã dùng hết số lượt của mã này.", "You've used this code the maximum number of times."},
                {"PROMO_SCOPE", "Mã này không áp dụng cho loại đơn này.", "This code doesn't apply to this kind of order."},
                {"PROMO_MIN_ORDER", "Đơn chưa đạt giá trị tối thiểu để dùng mã này.", "Your order is below this code's minimum."},
                {"PROMO_IS_GIFT", "Đây là mã TẶNG MÁY — nhập ở nút \"🎟 Nhập mã\" trong Máy của tôi.", "This is a gift-phone code — use \"🎟 Enter code\" in My phones."},
                {"PROMO_NOT_FOR_FREE", "Máy miễn phí không dùng mã giảm giá được.", "Discount codes can't be used on free phones."},
                {"PROMO_CTX", "Chọn cấu hình / số ngày trước rồi bấm Áp dụng.", "Choose the setup / days first, then Apply."},
                // 🛡️ bảo mật (SQL v29) — đặt TRƯỚC các mã ngắn để khớp đúng
                {"BLUE_DAY_CAP", "Hôm nay bạn đã nhận đủ Blue tối đa — mai quay lại nhé.", "You've reached today's Blue limit — come back tomorrow."},
                {"BLUE_HOLD", "Blue của bạn đang được tạm giữ để kiểm tra — liên hệ hỗ trợ.", "Your Blue is on hold for review — contact support."},
                {"BLUE_NEW_ACCOUNT", "Tài khoản mới — sau 24 giờ mới tích Blue được.", "New account — you can earn Blue after 24 hours."},
                {"MONEY_GUARD", "Bị chặn: không được tự cộng tiền.", "Blocked: you can't add money to yourself."},
                {"BLUE_GUARD", "Bị chặn: Blue chỉ đổi qua sổ Blue.", "Blocked."},
                {"MAX_AMOUNT", "Số tiền quá lớn.", "Amount too large."},
                {"banned", "⛔ Tài khoản đã bị cấm do vi phạm điều khoản sử dụng (gian lận / cày clone / lợi dụng lỗi). Nếu là nhầm lẫn, liên hệ hỗ trợ kèm tên đăng nhập.", "⛔ This account is banned for breaking the terms of use. If this is a mistake, contact support with your username."},
                // 💎 Tích Blue (SQL v27)
                {"BLUE_DONE", "Hôm nay bạn đã điểm danh rồi — quay lại ngày mai nhé.", "You've already checked in today — come back tomorrow."},
                {"BLUE_IP_LIMIT", "Mạng (wifi / 4G) này đã đủ số tài khoản nhận Blue hôm nay — mai thử lại nhé.", "Enough accounts on this network have claimed Blue today — try tomorrow."},
                {"BLUE_NEED_TOPUP", "Nạp tiền từ 10.000đ để mở khoá trả bằng Blue (Blue vẫn được tích bình thường).", "Top up to unlock paying with Blue."},
                {"BLUE_EMPTY", "Bạn chưa có Blue để trả.", "You don't have any Blue yet."},
                {"BLUE_NOT_FOR_FREE", "Máy miễn phí không trả bằng Blue được.", "Free phones can't be paid with Blue."},
                {"BLUE_OFF", "Tích Blue đang tạm tắt.", "Blue rewards are paused."},
                {"TASK_DONE", "Hôm nay bạn đã nhận nhiệm vụ này rồi.", "You've already claimed this mission today."},
                {"TASK_NOT_YET", "Chưa xong nhiệm vụ — làm xong rồi bấm nhận nhé.", "Mission not done yet — finish it, then claim."},
                {"TASK_OFF", "Nhiệm vụ này đang tạm tắt.", "This mission is paused."},
                {"BAD_TASK", "Nhiệm vụ không hợp lệ.", "Unknown mission."},
                // đổi Android (SQL v24)
                {"SWITCHING", "Máy đang đổi Android — chờ máy mới tạo xong (2–5 phút).", "This phone is switching Android — wait for the new phone (2–5 min)."},
                {"SWITCH_EXPIRING", "Máy còn dưới 30 phút — gia hạn trước rồi hãy đổi Android.", "Less than 30 minutes left — renew first, then switch Android."},
                {"SWITCH_BUSY", "Máy đang nâng cấp / gia hạn — chờ 1–2 phút rồi đổi Android.", "An upgrade or renewal is in progress — wait 1–2 minutes, then switch."},
                {"SWITCH_SAME", "Máy đang chạy bản Android này rồi.", "The phone already runs this Android version."},
                {"SWITCH_LIMIT", "Tài khoản đã dùng hết lượt đổi Android / máy chủ trong 24 giờ — thử lại sau.", "You've used all Android / server switches allowed in 24 hours — try again later."},
                {"NO_OTHER_SERVER", "Hiện chưa có máy chủ khác còn chỗ cho bản Android này — máy của bạn vẫn giữ nguyên, thử lại sau ít phút.", "No other server has room for this Android version right now — your phone is unchanged; try again in a few minutes."},
                {"cloudphone_switch_android", "Máy chủ chưa bật tính năng đổi Android.", "Switching Android isn't enabled on the server yet."},
                // giới thiệu bạn bè (SQL v24)
                {"REF_ALREADY", "Tài khoản đã nhận lời mời trước đó.", "This account has already accepted an invite."},
                {"REF_EMPTY", "Hãy nhập mã mời.", "Enter the invite code."},
                {"REF_INVALID", "Mã mời không đúng.", "Invalid invite code."},
                {"REF_SELF", "Không thể tự mời chính mình.", "You can't invite yourself."},
                {"REF_TOO_LATE", "Chỉ tài khoản mới (tạo trong 7 ngày, chưa nạp tiền) mới nhận lời mời.", "Only new accounts (under 7 days old, no top-ups yet) can accept an invite."},
                {"promo_redeem_gift", "Máy chủ chưa bật mã tặng máy.", "Gift codes aren't enabled yet."},
                {"cp_share_stop", "Máy chủ chưa hỗ trợ tắt chia sẻ — thu hồi từng mã bên dưới.", "Turning sharing off isn't available yet — revoke codes one by one."},
                {"Invalid login credentials", "Sai email hoặc mật khẩu.", "Wrong email or password."},
                {"Email not confirmed", "Email chưa xác nhận — mở hộp thư để xác nhận.", "Please confirm your email first."},
                {"USERNAME_TAKEN", "Tên đăng nhập đã có người dùng.", "This username is taken."},
                {"already registered", "Email này đã đăng ký.", "This email is already registered."},
                {"Password should be", "Mật khẩu phải từ 6 ký tự.", "Password must be at least 6 characters."},
                // 13/12a · #131: bảo mật tài khoản (đặt PW_TOO_MANY TRƯỚC TOO_MANY để không lẫn với nạp tiền)
                {"WRONG_PASSWORD", "Mật khẩu hiện tại không đúng.", "The current password is incorrect."},
                {"PW_TOO_MANY", "Thử quá nhiều lần — đợi vài phút rồi thử lại.", "Too many attempts — wait a few minutes and try again."},
                {"SAME_PASSWORD", "Mật khẩu mới phải khác mật khẩu hiện tại.", "The new password must be different from the current one."},
                {"WEAK_PASSWORD", "Mật khẩu mới quá yếu — dùng ít nhất 8 ký tự, có cả chữ và số.", "The new password is too weak — use at least 8 characters with letters and numbers."},
                {"REAUTH_NEEDED", "Vì an toàn, hãy đăng xuất rồi đăng nhập lại, sau đó đổi mật khẩu.", "For your safety, log out and back in, then change your password."},
                {"NO_EMAIL", "Không đọc được email tài khoản — đăng xuất rồi đăng nhập lại.", "Couldn't read the account email — log out and back in."},
                {"ADMIN_PROTECTED", "Tài khoản quản trị được bảo vệ — không đổi / đăng xuất từ đây.", "Admin accounts are protected — this can't be done here."},
                {"THIS_DEVICE", "Đây là thiết bị bạn đang dùng — bấm Đăng xuất ở cuối trang Tài khoản.", "This is the device you're using — tap Log out at the bottom of the Account page."},
                {"MFA_BAD_CODE", "Mã không đúng hoặc đã hết hạn — nhập mã mới trong Google Authenticator.", "Wrong or expired code — enter a new code from Google Authenticator."},
                {"SIGNED_OUT_ELSEWHERE", "Tài khoản vừa đổi mật khẩu hoặc đã đăng xuất khỏi mọi thiết bị — hãy đăng nhập lại.", "This account's password was changed or it was signed out of all devices — please log in again."},
                // 02/01 · #169 + #178: đăng nhập Google trên app Android
                {"APP_MA_SAI", "Lượt đăng nhập Google đã hết hạn. Bấm « Tiếp tục với Google » lại giúp mình.", "This Google sign-in has expired. Tap « Continue with Google » again."},
                {"SESSION_EXPIRED", "Phiên đăng nhập hết hạn, hãy đăng nhập lại.", "Session expired, please log in again."},
                {"NOT_LOGGED_IN", "Hãy đăng nhập.", "Please log in."},
                {"INSUFFICIENT_BALANCE", "Số dư không đủ.", "Not enough balance."},
                {"MIN_AMOUNT", "Số tiền thấp hơn mức nạp tối thiểu.", "The amount is below the minimum top-up."},
                {"TOO_MANY", "Bạn có quá nhiều lệnh nạp đang chờ. Thử lại sau ít phút.", "Too many pending top-ups. Try again in a few minutes."},
                {"FREE_NO_RENEW", "Máy miễn phí không gia hạn được — hãy thuê máy mới.", "Free phones can't be renewed — rent a new one."},
                {"FREE_NO_UPGRADE", "Máy miễn phí không nâng cấp được.", "Free phones can't be upgraded."},
                {"UPGRADE_PENDING", "Máy đang được nâng cấp, đợi khoảng 1 phút.", "An upgrade is in progress, wait about a minute."},
                {"BAD_UPGRADE", "Cấu hình nâng cấp không hợp lệ.", "Invalid upgrade."},
                {"FREE_ONE", "Máy miễn phí chỉ nhận 1 máy mỗi lần.", "Only one free phone at a time."},
                {"NO_PHONE", "Không tìm thấy máy (hoặc máy không phải của bạn).", "Phone not found (or not yours)."},
                {"MAINTENANCE", "Hệ thống đang bảo trì.", "Under maintenance."},
                {"OUT_OF_CAPACITY", "Máy chủ đã hết chỗ cho cấu hình này.", "Server is full for this configuration."},
                {"MAX_PER_USER", "Tài khoản đã đủ số máy cho phép — gia hạn hoặc xoá máy cũ để thuê máy khác.", "You already have the maximum number of phones."},
                {"FREE_USED", "Mỗi tài khoản chỉ được dùng thử 1 máy miễn phí — bạn đã nhận rồi.", "Only one free phone per account — already claimed."},
                {"FREE_OFF", "Ưu đãi miễn phí đã kết thúc.", "The free offer has ended."},
                {"FREE_LIMIT", "Máy miễn phí vượt cấu hình tối đa cho phép.", "The free phone exceeds the allowed configuration."},
                {"BAD_ANDROID", "Phiên bản Android này đang tạm ngưng — chọn bản khác.", "This Android version isn't available — pick another."},
                {"SERVER_OFFLINE", "Máy chủ điện thoại đang tạm ngưng.", "Phone server is offline."},
                {"PHONE_GONE", "Máy đã bị xoá vì hết hạn quá 30 phút.", "This phone was deleted after expiring."},
                {"PHONE_LOCKED", "Máy đang bị khoá.", "This phone is locked."},
                {"LOCKED", "⛔ Tài khoản đã bị cấm do vi phạm điều khoản sử dụng. Nếu là nhầm lẫn, liên hệ hỗ trợ kèm tên đăng nhập.", "⛔ This account is banned for breaking the terms of use. If this is a mistake, contact support with your username."},
                {"BAD_RAM", "RAM ngoài giới hạn.", "RAM out of range."},
                {"BAD_CPU", "CPU ngoài giới hạn.", "CPU out of range."},
                {"BAD_DAYS", "Số ngày ngoài giới hạn.", "Days out of range."},
                {"FPS_NOT_ACTIVE", "Máy phải đang chạy mới đổi FPS được.", "The phone must be running to change FPS."},
                {"FPS_WAIT", "Vừa đổi FPS xong — đợi vài giây rồi đổi tiếp nhé.", "FPS was just changed — wait a few seconds and try again."},
                {"cloudphone_set_fps", "Máy chủ chưa bật tính năng đổi FPS — thử lại sau ít phút.", "Changing FPS isn't enabled on the server yet — try again shortly."},
                {"BAD_FPS", "FPS ngoài giới hạn.", "FPS out of range."},
                {"FPS_TOO_HIGH", "Máy dưới 4 nhân chỉ chọn tối đa 60 FPS.", "Under 4 cores: max 60 FPS."},
                {"BAD_RES", "Độ phân giải không hợp lệ.", "Invalid resolution."},
                {"BAD_QTY", "Số lượng không hợp lệ.", "Invalid quantity."},
                {"OUT_OF_STOCK", "Đã hết hàng.", "Sold out."},
                {"BAD_CODE", "Mã không đúng, đã bị huỷ hoặc đã hết hạn.", "Wrong, cancelled or expired code."},
                {"CODE_USED", "Mã này đã có người dùng rồi.", "This code has already been used."},
                {"OWN_PHONE", "Đây là máy của chính bạn.", "This is your own phone."},
                {"ALREADY_SHARED", "Bạn đã được chia sẻ máy này rồi.", "This phone is already shared with you."},
                {"SHARE_LIMIT", "Máy đã có quá nhiều mã chia sẻ (tối đa 20).", "Too many share codes (max 20)."},
                {"PHONE_NOT_ACTIVE", "Máy phải đang chạy mới làm được việc này.", "The phone must be running to do this."},
                {"NOT_ALLOWED", "Bạn không có quyền làm việc này.", "Not allowed."},
                {"cp_share", "Tính năng chia sẻ chưa bật trên máy chủ.", "Sharing is not enabled yet."},
                // 16/11c: thêm mã web đã có mà app chưa có
                {"PROMO_IS_DISCOUNT", "Đây là mã giảm giá — nhập ở ô \"Mã giảm giá\" khi thanh toán (thuê / gia hạn / nâng cấp máy, mua hàng).", "This is a discount code — enter it in the \"Discount code\" box when you pay."},
                {"GIFT_CODE_SHORT", "Mã tặng máy tự đặt phải từ 10 ký tự trở lên (để khó đoán).", "Custom gift codes must be at least 10 characters."},
                {"NO_CODE", "Không tìm thấy mã.", "Code not found."},
                {"NODE_OFFLINE", "Máy chủ đã chọn đang mất kết nối hoặc ngừng nhận máy — chọn máy chủ khác hoặc Tự chọn.", "The chosen server is offline or not taking phones — pick another server or Auto."},
                {"NODE_FULL", "Máy chủ đã chọn không đủ chỗ cho cấu hình × số lượng này — chọn máy chủ khác hoặc Tự chọn.", "The chosen server doesn't have room for this setup — pick another server or Auto."},
                {"NODE_ANDROID", "Máy chủ đã chọn không chạy bản Android này.", "The chosen server doesn't run this Android version."},
                {"WEAK_PASS", "Mật khẩu phải từ 6 ký tự.", "Password must be at least 6 characters."},
                {"same_password", "Mật khẩu mới phải khác mật khẩu cũ.", "The new password must differ from the old one."},
                {"PW_NOT_CHANGED", "Mật khẩu chưa được đổi — thử lại.", "The password was not changed — try again."},
                {"BAD_PLAN", "Gói thời gian này không còn bán. Chọn gói khác.", "This rental plan is no longer available. Choose another."},
                {"NO_PRODUCT", "Sản phẩm không còn tồn tại.", "This product no longer exists."},
        };
        for (String[] k : map) if (m.contains(k[0])) return Ui.L(k[1], k[2]);
        if (m.isEmpty()) return Ui.L("Có lỗi, thử lại.", "Something went wrong.");
        if (!Ui.vi() && Srv.hasVi(m)) {                  // 16/11c: câu máy chủ tiếng Việt khi khách dùng English → bảng dịch / câu chung kèm mã lỗi
            String t = Srv.find(m.trim(), false);
            if (t != null) return t;
            java.util.regex.Matcher cm = java.util.regex.Pattern.compile("\\(([A-Z][A-Z0-9]*_[A-Z0-9_]+)\\)\\s*$").matcher(m.trim());
            return cm.find() ? "Something went wrong (" + cm.group(1) + ") — try again or contact support." : Srv.GENERIC;
        }
        return m;
    }
}
