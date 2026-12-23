package shop.blueroblox.app;

import android.content.Context;
import android.os.SystemClock;
import android.util.Base64;
import android.util.Log;

import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

/** Bộ nhớ đệm lúc mở app (mã hoá kiểu phong bì AES-256-GCM; khoá bọc qua AndroidKeyStore). */
final class Boot {
    private Boot() { }

    private static final String FILE_NAME = "boot.bin";
    private static final String TMP_NAME = "boot.tmp";
    private static final long SIX_HOURS_MS = 6L * 60L * 60L * 1000L;
    private static final long MAX_AGE_MS = 7L * 24L * 60L * 60L * 1000L;
    private static final int MAX_BYTES = 4 * 1024 * 1024;
    private static final Object LOCK = new Object();
    private static final SecureRandom RNG = new SecureRandom();
    private static final ExecutorService IO = Executors.newSingleThreadExecutor(r -> {
        Thread t = new Thread(r, "BRS-boot");
        t.setDaemon(true);
        return t;
    });

    private static String mem = null;
    private static String memUid = "";
    private static long memAt = 0;

    static void write(Context c, String body) {
        if (c == null || body == null || body.isEmpty()) return;
        final String uid = Api.uid;
        if (uid == null || uid.isEmpty()) return;
        final long now = System.currentTimeMillis();
        synchronized (LOCK) {
            if (uid.equals(memUid) && body.equals(mem) && now - memAt < SIX_HOURS_MS) return;
            mem = body;
            memUid = uid;
            memAt = now;
        }
        final Context app = c.getApplicationContext();
        try {
            IO.execute(() -> writeDisk(app, uid, now, body));
        } catch (Throwable ignored) { }
    }

    private static void writeDisk(Context app, String uid, long now, String body) {
        byte[] key = new byte[32];
        try {
            if (!uid.equals(Api.uid)) { deleteFiles(app); return; }
            RNG.nextBytes(key);
            String sealedKey = Api.seal(Base64.encodeToString(key, Base64.NO_WRAP));
            if (sealedKey == null || sealedKey.isEmpty()) return;
            byte[] iv = new byte[12];
            RNG.nextBytes(iv);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, iv));
            cipher.updateAAD(("cb-boot-1|" + uid).getBytes(StandardCharsets.UTF_8));
            byte[] ct = cipher.doFinal((now + "\n" + body).getBytes(StandardCharsets.UTF_8));
            byte[] blob = new byte[iv.length + ct.length];
            System.arraycopy(iv, 0, blob, 0, iv.length);
            System.arraycopy(ct, 0, blob, iv.length, ct.length);
            byte[] out = (sealedKey + "\n" + Base64.encodeToString(blob, Base64.NO_WRAP)).getBytes(StandardCharsets.UTF_8);
            if (!uid.equals(Api.uid)) { deleteFiles(app); return; }
            File dir = app.getFilesDir();
            File tmp = new File(dir, TMP_NAME);
            File dst = new File(dir, FILE_NAME);
            try (FileOutputStream fos = new FileOutputStream(tmp)) {
                fos.write(out);
                fos.flush();
            }
            if (!tmp.renameTo(dst)) tmp.delete();
            if (!uid.equals(Api.uid)) deleteFiles(app);
        } catch (Throwable ignored) {
            try { new File(app.getFilesDir(), TMP_NAME).delete(); } catch (Throwable ignored2) { }
        } finally {
            Arrays.fill(key, (byte) 0);
        }
    }

    static JSONObject read(Context c) {
        try {
            long t0 = SystemClock.elapsedRealtime();
            if (c == null) return null;
            String uid = Api.uid;
            if (uid == null || uid.isEmpty()) return null;
            String mBody = null;
            long mAt = 0;
            synchronized (LOCK) {
                if (uid.equals(memUid) && mem != null) {
                    mBody = mem;
                    mAt = memAt;
                }
            }
            if (mBody != null) {
                JSONObject o = validate(mBody, mAt, uid);
                if (o != null) {
                    long ms = SystemClock.elapsedRealtime() - t0;
                    Log.i("CloudBlueBoot", "read " + ms + " ms · " + mBody.getBytes(StandardCharsets.UTF_8).length + " B · mem");
                    return o;
                }
                return null;
            }
            File f = new File(c.getFilesDir(), FILE_NAME);
            if (!f.isFile()) return null;
            long len = f.length();
            if (len <= 0 || len > MAX_BYTES) return null;
            byte[] rawBytes;
            try (FileInputStream fis = new FileInputStream(f); ByteArrayOutputStream bos = new ByteArrayOutputStream((int) len)) {
                byte[] buf = new byte[16384];
                int n;
                while ((n = fis.read(buf)) > 0) bos.write(buf, 0, n);
                rawBytes = bos.toByteArray();
            }
            String raw = new String(rawBytes, StandardCharsets.UTF_8);
            int nl = raw.indexOf('\n');
            if (nl <= 0 || nl >= raw.length() - 1) return null;
            String line1 = raw.substring(0, nl).trim();
            String line2 = raw.substring(nl + 1).trim();
            String keyB64 = Api.open(line1);
            if (keyB64 == null || keyB64.isEmpty()) return null;
            byte[] key = Base64.decode(keyB64, Base64.NO_WRAP);
            if (key.length != 32) return null;
            byte[] blob = Base64.decode(line2, Base64.NO_WRAP);
            if (blob.length <= 12 + 16) return null;
            String plain;
            try {
                Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
                cipher.init(Cipher.DECRYPT_MODE, new SecretKeySpec(key, "AES"), new GCMParameterSpec(128, blob, 0, 12));
                cipher.updateAAD(("cb-boot-1|" + uid).getBytes(StandardCharsets.UTF_8));
                plain = new String(cipher.doFinal(blob, 12, blob.length - 12), StandardCharsets.UTF_8);
            } finally {
                Arrays.fill(key, (byte) 0);
            }
            int p = plain.indexOf('\n');
            if (p <= 0 || p >= plain.length() - 1) return null;
            long at = Long.parseLong(plain.substring(0, p).trim());
            String body = plain.substring(p + 1);
            JSONObject o = validate(body, at, uid);
            if (o == null) return null;
            synchronized (LOCK) {
                if (uid.equals(Api.uid)) {
                    mem = body;
                    memUid = uid;
                    memAt = at;
                }
            }
            long ms = SystemClock.elapsedRealtime() - t0;
            Log.i("CloudBlueBoot", "read " + ms + " ms · " + rawBytes.length + " B · disk");
            return o;
        } catch (Throwable ignored) {
            return null;
        }
    }

    private static JSONObject validate(String body, long at, String uid) {
        try {
            long now = System.currentTimeMillis();
            if (at <= 0 || at > now || now - at > MAX_AGE_MS) return null;
            JSONObject o = new JSONObject(body);
            if (o.optInt("v", 0) != 1) return null;
            if (!uid.equals(o.optString("uid", ""))) return null;
            String ver = Api.version == null ? "" : Api.version;
            if (!ver.equals(o.optString("app", ""))) return null;
            return o;
        } catch (Throwable ignored) {
            return null;
        }
    }

    static void clear(Context c) {
        synchronized (LOCK) {
            mem = null;
            memUid = "";
            memAt = 0;
        }
        if (c == null) return;
        final Context app = c.getApplicationContext();
        deleteFiles(app);
        try {
            IO.execute(() -> deleteFiles(app));
        } catch (Throwable ignored) { }
    }

    private static void deleteFiles(Context c) {
        try { new File(c.getFilesDir(), FILE_NAME).delete(); } catch (Throwable ignored) { }
        try { new File(c.getFilesDir(), TMP_NAME).delete(); } catch (Throwable ignored) { }
    }
}
