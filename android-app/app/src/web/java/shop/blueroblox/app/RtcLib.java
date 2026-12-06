package shop.blueroblox.app;

import android.content.Context;
import android.os.Build;
import android.os.SystemClock;
import android.util.Log;

import org.webrtc.NativeLibraryLoader;

import java.io.BufferedInputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;
import java.util.zip.GZIPInputStream;

/**
 * 06/12f · Bộ WebRTC (libjingle_peerconnection_so.so) cho BẢN WEB.
 *
 * Không đóng .so vào APK (APK 32,8 MB → ~2 MB, mỗi lần cập nhật app vẫn nhẹ). Lần đầu mở màn điều khiển, app tải 1 lần đúng loại CPU
 * (arm64-v8a 5,4 MB · armeabi-v7a 3,9 MB · x86_64 5,4 MB, nén gzip) từ &lt;web&gt;/download/webrtc/ (dự phòng GitHub), kiểm sha256 + cỡ
 * GHIM SẴN trong app rồi mới lưu (chỉ đọc) vào files/webrtc/ — giữ qua các lần cập nhật app. Chưa tải xong / tải lỗi / CPU lạ → đi TCP
 * như cũ (lần mở máy sau mới đi UDP). APK nào có sẵn .so (bản thử) → nạp như cũ, không tải.
 * Bản CH Play có lớp RtcLib riêng (src/play): .so nằm trong gói của Play, KHÔNG có mã tải thư viện (chính sách Google Play).
 */
final class RtcLib {
    private static final String TAG = "BRS-rtc";
    static final String NAME = "jingle_peerconnection_so";
    static final String VER = "1.3.8";                                 // khớp io.getstream:stream-webrtc-android trong build.gradle
    private static final long MAX_BYTES = 40L << 20;
    private static final long REFETCH_MS = 10 * 60_000L;               // tải lỗi → 10 phút sau mới thử lại (mỗi tiến trình)

    /** {abi, sha256 của .so gốc, cỡ byte} — lấy từ stream-webrtc-android-1.3.8.aar (Maven Central); CI android-app.yml đối chiếu lại. */
    static final String[][] PINS = {
            {"arm64-v8a", "4e9d2df81f7db6d184a9d0024e6f9825c6325c3ee54a8d61ef657f02ef8d85e7", "11541096"},
            {"armeabi-v7a", "5c4e33201809f56eb41ead202000f7ba8afa0a87ce159af96d18d940622c5c78", "6574072"},
            {"x86_64", "36272820d42b34f29fed7a11a4eecccedee3bfe86c45f280e0be5c5b246f133d", "12819952"},
    };

    private static final Object LOCK = new Object();
    private static volatile boolean tried = false;                     // đã kiểm ít nhất 1 lần (prepare)
    private static volatile boolean ok = false;                        // nạp được: có sẵn trong APK hoặc file đã tải + đúng sha256
    private static volatile boolean bundled = false;
    private static volatile boolean fetching = false;
    private static volatile long lastFetchAt = 0L;
    private static volatile String path = "";
    private static volatile String why = "";

    private RtcLib() { }

    /** false = chắc chắn chưa dùng được (đã kiểm: chưa tải / CPU lạ). Chưa kiểm lần nào → true (để màn điều khiển kiểm trên luồng nền). */
    static boolean maybeReady() { return !tried || ok; }

    static String why() { return why; }

    /**
     * Kiểm (luồng nền — đọc file ~12 MB để tính sha256, 1 lần / tiến trình): .so có sẵn trong APK, hoặc file đã tải đúng sha256.
     * Chưa có → tự tải nền (lần mở máy sau mới đi UDP) rồi trả false.
     */
    static boolean prepare(Context c) {
        if (ok) return true;
        final Context app = c == null ? null : c.getApplicationContext();
        synchronized (LOCK) {
            if (ok) return true;
            try {
                System.loadLibrary(NAME);
                bundled = true; ok = true; tried = true; why = "";
                return true;
            } catch (Throwable ignored) { }
            final String[] pin = pin();
            if (pin == null || app == null) {
                tried = true;
                why = "CPU " + abis() + " chưa có bộ UDP";
                return false;
            }
            File f = file(app, pin[0]);
            try {
                if (f.isFile() && f.length() == Long.parseLong(pin[2]) && pin[1].equals(sha256(f))) {
                    path = f.getAbsolutePath(); ok = true; tried = true; why = "";
                    cleanup(f);
                    return true;
                }
            } catch (Throwable t) {
                Log.w(TAG, "06/12f: đọc bộ UDP lỗi: " + t);
            }
            if (f.exists() && !f.delete()) Log.w(TAG, "06/12f: không xoá được bộ UDP hỏng");
            tried = true;
            why = Ui.L("đang tải bộ UDP lần đầu", "downloading UDP engine");
        }
        fetchAsync(app);
        return false;
    }

    /** Bộ nạp cho PeerConnectionFactory.InitializationOptions (null = nạp mặc định từ APK). */
    static NativeLibraryLoader loader() {
        if (bundled || !ok || path.isEmpty()) return null;
        final String p = path;
        return name -> {
            try {
                if (NAME.equals(name)) System.load(p); else System.loadLibrary(name);
                return true;
            } catch (Throwable t) {
                why = "nạp bộ UDP lỗi: " + t.getClass().getSimpleName();
                Log.w(TAG, "06/12f: " + why + " " + t.getMessage());
                return false;
            }
        };
    }

    /** Tải nền (1 luồng, tối đa 1 lần / 10 phút mỗi tiến trình): web → GitHub; kiểm cỡ + sha256 rồi mới đổi tên thành file thật. */
    static void fetchAsync(Context c) {
        final String[] pin = pin();
        if (ok || pin == null || c == null) return;
        final Context app = c.getApplicationContext();
        final long now = SystemClock.elapsedRealtime();
        synchronized (LOCK) {
            if (fetching || (lastFetchAt != 0L && now - lastFetchAt < REFETCH_MS)) return;
            fetching = true;
            lastFetchAt = now;
        }
        Thread t = new Thread(() -> {
            try {
                fetch(app, pin);
            } catch (Throwable e) {
                why = Ui.L("tải bộ UDP lỗi", "UDP engine download failed") + ": " + e.getClass().getSimpleName()
                        + (e.getMessage() == null ? "" : " " + e.getMessage());
                Log.w(TAG, "06/12f: " + why);
            } finally {
                fetching = false;
            }
        }, "BRS-rtclib");
        t.setDaemon(true);
        t.setPriority(Thread.MIN_PRIORITY);
        t.start();
    }

    private static void fetch(Context app, String[] pin) throws Exception {
        File dst = file(app, pin[0]);
        File dir = dst.getParentFile();
        if (dir != null && !dir.isDirectory() && !dir.mkdirs()) throw new IOException("mkdir");
        File tmp = new File(dir, dst.getName() + ".part");
        String web = Api.WEB;
        String[] bases = (web != null && web.startsWith("https://"))
                ? new String[]{web + "/download/webrtc/", Api.GH_DL + "/webrtc/"}
                : new String[]{Api.GH_DL + "/webrtc/"};
        Exception last = null;
        for (String base : bases) {
            long t0 = SystemClock.elapsedRealtime();
            try {
                download(base + VER + "-" + pin[0] + ".so.gz", tmp, pin);
                if (dst.exists() && !dst.delete()) throw new IOException("xoá file cũ");
                if (!tmp.renameTo(dst)) throw new IOException("đổi tên");
                //noinspection ResultOfMethodCallIgnored
                dst.setReadOnly();                                      // Android 14+: mã nạp động phải là file chỉ đọc
                synchronized (LOCK) {
                    path = dst.getAbsolutePath(); ok = true; why = "";
                }
                cleanup(dst);
                Log.i(TAG, "06/12f: đã tải bộ UDP " + pin[0] + " (" + (SystemClock.elapsedRealtime() - t0) + " ms) — lần mở máy kế tiếp đi UDP");
                return;
            } catch (Exception e) {
                last = e;
                //noinspection ResultOfMethodCallIgnored
                tmp.delete();
                Log.w(TAG, "06/12f: tải bộ UDP từ " + base + " lỗi: " + e);
            }
        }
        throw last != null ? last : new IOException("không có nguồn");
    }

    private static void download(String url, File tmp, String[] pin) throws Exception {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(10_000);
        c.setReadTimeout(30_000);
        c.setUseCaches(false);
        c.setInstanceFollowRedirects(true);
        c.setRequestProperty("Accept-Encoding", "identity");
        try {
            int code = c.getResponseCode();
            if (code != 200) throw new IOException("HTTP " + code);
            long len = c.getContentLengthLong();
            if (len > MAX_BYTES) throw new IOException("quá lớn");
            final long want = Long.parseLong(pin[2]);
            MessageDigest md = MessageDigest.getInstance("SHA-256");
            long n = 0;
            try (InputStream raw0 = c.getInputStream()) {
                BufferedInputStream raw = new BufferedInputStream(raw0, 64 * 1024);
                raw.mark(4);
                int b0 = raw.read(), b1 = raw.read();
                raw.reset();
                InputStream in = (b0 == 0x1f && b1 == 0x8b) ? new GZIPInputStream(raw, 64 * 1024) : raw;
                try (OutputStream out = new FileOutputStream(tmp)) {
                    byte[] buf = new byte[64 * 1024];
                    int k;
                    while ((k = in.read(buf)) > 0) {
                        n += k;
                        if (n > want || n > MAX_BYTES) throw new IOException("cỡ sai");
                        md.update(buf, 0, k);
                        out.write(buf, 0, k);
                    }
                    out.flush();
                }
            }
            if (n != want) throw new IOException("thiếu dữ liệu " + n + "/" + want);
            if (!pin[1].equals(hex(md.digest()))) throw new IOException("sha256 sai");
        } finally {
            c.disconnect();
        }
    }

    /** ABI của tiến trình (APK bản web không còn .so → Android chạy app theo ABI chính của máy) có trong PINS; không có → null. */
    static String[] pin() {
        String[] list;
        if (Build.VERSION.SDK_INT >= 23) list = android.os.Process.is64Bit() ? Build.SUPPORTED_64_BIT_ABIS : Build.SUPPORTED_32_BIT_ABIS;
        else list = Build.SUPPORTED_ABIS;
        if (list == null) return null;
        for (String a : list) for (String[] p : PINS) if (p[0].equals(a)) return p;
        return null;
    }

    private static String abis() {
        try { return String.join(",", Build.SUPPORTED_ABIS); } catch (Throwable t) { return "?"; }
    }

    static File file(Context app, String abi) {
        return new File(new File(app.getFilesDir(), "webrtc"), "lib" + NAME + "-" + VER + "-" + abi + ".so");
    }

    /** Xoá bản cũ (đổi VER / đổi ABI) để không đầy bộ nhớ. */
    private static void cleanup(File keep) {
        File dir = keep.getParentFile();
        File[] all = dir == null ? null : dir.listFiles();
        if (all == null) return;
        for (File x : all) {
            if (!x.getName().equals(keep.getName()) && !x.getName().endsWith(".part")) {
                //noinspection ResultOfMethodCallIgnored
                x.delete();
            }
        }
    }

    private static String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] buf = new byte[64 * 1024];
            int k;
            while ((k = in.read(buf)) > 0) md.update(buf, 0, k);
        }
        return hex(md.digest());
    }

    private static String hex(byte[] b) {
        StringBuilder s = new StringBuilder(b.length * 2);
        for (byte x : b) s.append(String.format(Locale.ROOT, "%02x", x & 0xff));
        return s.toString();
    }
}
