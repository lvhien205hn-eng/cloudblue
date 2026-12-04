/*
 * CloudBlue — thêm vào scrcpy-server 2.4 (Apache License 2.0, Genymobile) để máy chủ lấy được hình của app CHẶN CHỤP MÀN (FLAG_SECURE).
 *
 * scrcpy 2.4 tạo màn ảo KHÔNG bảo mật từ Android 11 (quyền shell không được tạo màn ảo bảo mật) → mọi cửa sổ FLAG_SECURE (ngân hàng,
 * ví, nhiều game / app chat…) hiện ĐEN trên web. SurfaceFlinger vẫn cho uid system (1000) / graphics (1003) tạo màn ảo bảo mật
 * (Android 15 cho cả root). Máy chủ CloudBlue chạy bản này bằng uid 1000 (root → cpsu-su 1000) → createDisplay(secure=true).
 * Không được (máy không cho, hàm không có) → trả null → scrcpy làm y như bản gốc (màn ảo thường).
 *
 * Android 14+: android.view.SurfaceControl.createDisplay có thể không còn → thử com.android.server.display.DisplayControl
 * (services.jar — cùng cách scrcpy 2.4 đã dùng cho getPhysicalDisplayIds).
 */
package com.genymobile.scrcpy;

import android.os.Build;
import android.os.IBinder;

import java.lang.reflect.Method;
import java.util.Collections;
import java.util.IdentityHashMap;
import java.util.Set;

public final class CbSec {

    private static Class<?> dcClass;
    private static boolean dcTried;
    private static boolean said;
    private static final Set<IBinder> FROM_DC = Collections.newSetFromMap(new IdentityHashMap<IBinder, Boolean>());

    private CbSec() {
    }

    /** uid này có thể được SurfaceFlinger cho tạo màn ảo bảo mật (Android 11+). */
    public static boolean privileged() {
        int uid = android.os.Process.myUid();
        return uid == 1000 || uid == 1003 || uid == 0;
    }

    private static void say(String msg) {
        // In 1 lần / tiến trình (scrcpy tạo lại màn ảo mỗi lần xoay) — máy chủ đọc dòng "CBSEC …" để biết chế độ đang chạy.
        if (said) {
            return;
        }
        said = true;
        Ln.w("CBSEC " + msg + " uid=" + android.os.Process.myUid() + " sdk=" + Build.VERSION.SDK_INT);
    }

    private static Class<?> displayControl() {
        if (!dcTried) {
            dcTried = true;
            try {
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
            } catch (Throwable e) {
                dcClass = null;
            }
        }
        return dcClass;
    }

    /** Màn ảo BẢO MẬT (null = không tạo được → scrcpy dùng cách gốc). */
    public static IBinder createSecure(String name) {
        String why = "";
        try {
            Class<?> sc = Class.forName("android.view.SurfaceControl");
            IBinder d = (IBinder) sc.getMethod("createDisplay", String.class, boolean.class).invoke(null, name, true);
            if (d != null) {
                say("on api=SurfaceControl");
                return d;
            }
            why = "SurfaceControl=null";
        } catch (Throwable e) {
            why = "SurfaceControl:" + e.getClass().getSimpleName();
        }
        if (Build.VERSION.SDK_INT >= 34) {
            Class<?> dc = displayControl();
            if (dc == null) {
                why += " DisplayControl:load";
            } else {
                for (String mn : new String[] {"createVirtualDisplay", "createDisplay"}) {
                    try {
                        IBinder d = (IBinder) dc.getMethod(mn, String.class, boolean.class).invoke(null, name, true);
                        if (d != null) {
                            synchronized (FROM_DC) {
                                FROM_DC.add(d);
                            }
                            say("on api=DisplayControl." + mn);
                            return d;
                        }
                        why += " " + mn + "=null";
                    } catch (NoSuchMethodException e) {
                        // thử tên kế
                    } catch (Throwable e) {
                        why += " " + mn + ":" + e.getClass().getSimpleName();
                    }
                }
            }
        }
        say("off " + why);
        return null;
    }

    /** Màn ảo do DisplayControl tạo → huỷ bằng DisplayControl. true = đã xử lý. */
    public static boolean destroy(IBinder token) {
        synchronized (FROM_DC) {
            if (token == null || !FROM_DC.remove(token)) {
                return false;
            }
        }
        Class<?> dc = displayControl();
        if (dc != null) {
            for (String mn : new String[] {"destroyVirtualDisplay", "destroyDisplay"}) {
                try {
                    dc.getMethod(mn, IBinder.class).invoke(null, token);
                    return true;
                } catch (Throwable e) {
                    // thử tên kế
                }
            }
        }
        return true;
    }
}
