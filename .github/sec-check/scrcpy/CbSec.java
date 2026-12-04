/*
 * CloudBlue — thêm vào scrcpy-server 2.4 (Apache License 2.0, Genymobile) để máy chủ lấy được hình của app CHẶN CHỤP MÀN (FLAG_SECURE).
 *
 * scrcpy 2.4 tạo màn ảo KHÔNG bảo mật từ Android 11 (quyền shell không được tạo màn ảo bảo mật) → mọi cửa sổ FLAG_SECURE (ngân hàng,
 * ví, VPN, nhiều game / app chat…) hiện ĐEN trên web. SurfaceFlinger (Android 11 → 15) vẫn cho uid system (1000) / graphics (1003) tạo
 * màn ảo BẢO MẬT → máy chủ CloudBlue chạy bản này bằng uid 1000 (root → cpsu-su 1000, hoặc daemon cpsu) → màn ảo bảo mật.
 *   - Android 11–13: android.view.SurfaceControl.createDisplay(name, true) + các hàm tĩnh setDisplaySurface… (như scrcpy gốc).
 *   - Android 14+: SurfaceControl không còn createDisplay / setDisplaySurface tĩnh → com.android.server.display.DisplayControl
 *     (services.jar + libandroid_servers: createVirtualDisplay (15) / createDisplay (14)) + SurfaceControl.Transaction (setDisplaySurface,
 *     setDisplayProjection, setDisplayLayerStack, apply). Đo trong CI sec-check + MuMu 15 thật (04/12).
 * MuMu 15 KHÔNG debuggable → cài đặt "disable_secure_windows" (bản 04/12a) bị Android bỏ qua → phải dùng đường này.
 * Không được (máy không cho) → ném lỗi / null → scrcpy làm y như bản gốc (màn ảo thường). Không bao giờ để scrcpy sập vì phần này.
 */
package com.genymobile.scrcpy;

import com.genymobile.scrcpy.wrappers.SurfaceControl;

import android.graphics.Rect;
import android.os.Build;
import android.os.IBinder;
import android.view.Surface;

import java.lang.reflect.Method;

public final class CbSec {

    private static boolean saidOn;
    private static boolean saidOff;
    private static Class<?> dcClass;

    private CbSec() {
    }

    /** Android 14+ (SurfaceControl không còn hàm tĩnh tạo màn) → dùng DisplayControl. */
    public static boolean isNew() {
        return Build.VERSION.SDK_INT >= 34;
    }

    /** Android 11+ + uid có thể được SurfaceFlinger cho tạo màn ảo bảo mật (uid 0 bị từ chối, nhưng vẫn thử để báo "off"). */
    public static boolean privileged() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R) {
            return false;
        }
        int uid = android.os.Process.myUid();
        return uid == 1000 || uid == 1003 || uid == 0;
    }

    private static String tag() {
        return " uid=" + android.os.Process.myUid() + " sdk=" + Build.VERSION.SDK_INT;
    }

    // In 1 lần / tiến trình (scrcpy tạo lại màn ảo mỗi lần xoay) — máy chủ đọc dòng "CBSEC on …" / "CBSEC off …" để biết chế độ đang chạy.
    private static void sayOn(String msg) {
        if (!saidOn) {
            saidOn = true;
            Ln.w("CBSEC on " + msg + tag());
        }
    }

    private static void sayOff(String msg) {
        if (!saidOff) {
            saidOff = true;
            Ln.w("CBSEC off " + msg + tag());
        }
    }

    private static Class<?> displayControl() throws Exception {
        if (dcClass == null) {
            Class<?> f = Class.forName("com.android.internal.os.ClassLoaderFactory");
            Method m = f.getDeclaredMethod("createClassLoader", String.class, String.class, String.class, ClassLoader.class, int.class,
                    boolean.class, String.class);
            ClassLoader cl = (ClassLoader) m.invoke(null, "/system/framework/services.jar", null, null, ClassLoader.getSystemClassLoader(), 0,
                    true, null);
            Class<?> c = cl.loadClass("com.android.server.display.DisplayControl");
            Method load = Runtime.class.getDeclaredMethod("loadLibrary0", Class.class, String.class);
            load.setAccessible(true);
            load.invoke(Runtime.getRuntime(), c, "android_servers");
            dcClass = c;
        }
        return dcClass;
    }

    private static String why(Throwable e) {
        Throwable c = e;
        while (c.getCause() != null && c.getCause() != c) {
            c = c.getCause();
        }
        String m = c.getMessage();
        return c.getClass().getSimpleName() + (m != null ? "(" + m.replace(' ', '_') + ")" : "");
    }

    /**
     * Màn ảo BẢO MẬT đã gắn sẵn surface + vùng chiếu + layerStack (null = không tạo được → scrcpy dùng cách gốc).
     * Lỗi giữa chừng → tự huỷ màn đã tạo, trả null.
     */
    public static IBinder open(String name, Surface surface, int orientation, Rect deviceRect, Rect displayRect, int layerStack) {
        IBinder d = null;
        String api = isNew() ? "DisplayControl" : "SurfaceControl";
        try {
            if (isNew()) {
                Class<?> c = displayControl();
                Method m;
                try {
                    m = c.getMethod("createVirtualDisplay", String.class, boolean.class);       // Android 15+
                } catch (NoSuchMethodException e) {
                    m = c.getMethod("createDisplay", String.class, boolean.class);              // Android 14
                }
                d = (IBinder) m.invoke(null, name, true);
            } else {
                d = SurfaceControl.createDisplay(name, true);
            }
            if (d == null) {
                sayOff(api + "=null");
                return null;
            }
            setSurface(d, surface, orientation, deviceRect, displayRect, layerStack);
            sayOn("api=" + api);
            return d;
        } catch (Throwable e) {
            sayOff(api + ":" + why(e));
            if (d != null) {
                destroy(d);
            }
            return null;
        }
    }

    private static void setSurface(IBinder d, Surface surface, int orientation, Rect deviceRect, Rect displayRect, int layerStack)
            throws Exception {
        if (!isNew()) {
            SurfaceControl.openTransaction();
            try {
                SurfaceControl.setDisplaySurface(d, surface);
                SurfaceControl.setDisplayProjection(d, orientation, deviceRect, displayRect);
                SurfaceControl.setDisplayLayerStack(d, layerStack);
            } finally {
                SurfaceControl.closeTransaction();
            }
            return;
        }
        Class<?> tc = Class.forName("android.view.SurfaceControl$Transaction");
        Object t = tc.getConstructor().newInstance();
        tc.getMethod("setDisplaySurface", IBinder.class, Surface.class).invoke(t, d, surface);
        tc.getMethod("setDisplayProjection", IBinder.class, int.class, Rect.class, Rect.class).invoke(t, d, orientation, deviceRect, displayRect);
        tc.getMethod("setDisplayLayerStack", IBinder.class, int.class).invoke(t, d, layerStack);
        tc.getMethod("apply").invoke(t);
    }

    /** Huỷ màn ảo do open() tạo (không bao giờ ném lỗi). */
    public static void destroy(IBinder d) {
        try {
            if (!isNew()) {
                SurfaceControl.destroyDisplay(d);
                return;
            }
            Class<?> c = displayControl();
            try {
                c.getMethod("destroyVirtualDisplay", IBinder.class).invoke(null, d);        // Android 15+
            } catch (NoSuchMethodException e) {
                c.getMethod("destroyDisplay", IBinder.class).invoke(null, d);               // Android 14
            }
        } catch (Throwable e) {
            Ln.w("CBSEC destroy " + why(e));
        }
    }
}
