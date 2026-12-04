/*
 * CloudBlue — thêm vào scrcpy-server 2.4 (Apache License 2.0, Genymobile) để máy chủ lấy được hình của app CHẶN CHỤP MÀN (FLAG_SECURE).
 *
 * scrcpy 2.4 tạo màn ảo KHÔNG bảo mật từ Android 11 (quyền shell không được tạo màn ảo bảo mật) → mọi cửa sổ FLAG_SECURE (ngân hàng,
 * ví, nhiều game / app chat…) hiện ĐEN trên web. SurfaceFlinger Android 12–13 vẫn cho uid system (1000) / graphics (1003) tạo màn ảo
 * bảo mật → máy chủ CloudBlue chạy bản này bằng uid 1000 (root → cpsu-su 1000) → createDisplay(secure=true).
 * Đo trong CI sec-check (04/12): Android 12 uid 1000 → thấy app (đỏ), root (uid 0) → SurfaceFlinger từ chối (null).
 * Android 14+: android.view.SurfaceControl không còn createDisplay / setDisplaySurface → KHÔNG dùng ở đây (scrcpy tự dùng DisplayManager như
 * bản gốc); máy chủ bật cài đặt "disable_secure_windows" thay thế (CI: Android 15 → thấy app).
 * Không được (máy không cho) → trả null → scrcpy làm y như bản gốc (màn ảo thường).
 */
package com.genymobile.scrcpy;

import android.os.Build;
import android.os.IBinder;

public final class CbSec {

    private static boolean said;

    private CbSec() {
    }

    /** Android 11–13 + uid có thể được SurfaceFlinger cho tạo màn ảo bảo mật. */
    public static boolean privileged() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.R || Build.VERSION.SDK_INT >= 34) {
            return false;
        }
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

    /** Màn ảo BẢO MẬT (null = không tạo được → scrcpy dùng cách gốc). */
    public static IBinder createSecure(String name) {
        try {
            Class<?> sc = Class.forName("android.view.SurfaceControl");
            IBinder d = (IBinder) sc.getMethod("createDisplay", String.class, boolean.class).invoke(null, name, true);
            if (d != null) {
                say("on api=SurfaceControl");
                return d;
            }
            say("off SurfaceControl=null");
        } catch (Throwable e) {
            say("off SurfaceControl:" + e.getClass().getSimpleName());
        }
        return null;
    }
}
