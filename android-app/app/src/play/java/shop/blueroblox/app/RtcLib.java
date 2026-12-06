package shop.blueroblox.app;

import android.content.Context;

import org.webrtc.NativeLibraryLoader;

/**
 * 06/12f · Bản CH Play: bộ WebRTC (.so) nằm sẵn trong gói của Google Play (Play tự chia theo loại CPU) — nạp như cũ,
 * KHÔNG có mã tải thư viện (chính sách Google Play cấm tải mã chạy được ngoài Play). Bản web: src/web/.../RtcLib.java.
 */
final class RtcLib {
    static final String NAME = "jingle_peerconnection_so";

    private RtcLib() { }

    static boolean maybeReady() { return true; }

    static String why() { return ""; }

    static boolean prepare(Context c) { return true; }

    static NativeLibraryLoader loader() { return null; }

    static void fetchAsync(Context c) { }
}
