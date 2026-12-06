/*
 * CloudBlue — thêm vào scrcpy-server 2.4 (Apache License 2.0, Genymobile): LỆNH TẠI CHỖ cho bộ nén, không phải bật lại.
 *
 * 06/12g · Trước: máy chủ muốn đổi bitrate (mạng khách 4G lên / xuống) hoặc xin khung khoá (khách mất gói, đường UDP báo PLI) đều phải
 * TẮT scrcpy rồi bật lại → hình đứng ~0,3–1 giây mỗi lần, trên 4G dao động xảy ra liên tục → "lag kinh khủng".
 * Nay máy chủ gửi lệnh ngược trên CHÍNH socket hình (socket hai chiều, scrcpy gốc không đọc chiều này — giống cbvideo / A9Video):
 *   'K'                → MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME (khung IDR ngay)
 *   'B' + int32 (BE)   → MediaCodec.PARAMETER_KEY_VIDEO_BITRATE (bit/giây, kẹp 100 kbps … 60 Mbps) — lần bật lại sau (xoay màn) giữ mức mới
 * Byte lạ → bỏ qua. Bộ nén chưa chạy / đang bật lại → lệnh K bị bỏ (máy chủ tự xin lại), lệnh B được nhớ cho lần cấu hình kế.
 * Báo 1 dòng "CBCMD on" (Ln.w — máy chủ chạy log_level=warn) để máy chủ biết bản này hiểu lệnh; bản scrcpy gốc không báo → máy chủ bật lại như cũ.
 */
package com.genymobile.scrcpy;

import android.media.MediaCodec;
import android.net.LocalSocket;
import android.os.Bundle;

import java.io.DataInputStream;
import java.io.IOException;

public final class CbCmd {

    private static final int MIN_BPS = 100_000;
    private static final int MAX_BPS = 60_000_000;

    private static volatile MediaCodec codec;
    private static volatile int bitRate;            // 0 = theo tham số lúc mở (video_bit_rate)
    private static volatile boolean started;

    private CbCmd() {
    }

    /** SurfaceEncoder: bộ nén vừa start() → nhận lệnh. */
    public static void attach(MediaCodec c) {
        codec = c;
        int b = bitRate;
        if (b > 0) {
            setBitRate(c, b);                       // lệnh B tới lúc đang bật lại → áp ngay khi bộ nén chạy
        }
    }

    /** SurfaceEncoder: bộ nén sắp stop() / reset() → thôi nhận lệnh. */
    public static void detach(MediaCodec c) {
        if (codec == c) {
            codec = null;
        }
    }

    /** Bitrate dùng khi (cấu hình lại) bộ nén: mức lệnh B gần nhất, chưa có thì mức lúc mở. */
    public static int bitRate(int def) {
        int b = bitRate;
        return b > 0 ? b : def;
    }

    /** DesktopConnection: luồng đọc lệnh trên socket hình (1 luồng / tiến trình, tự kết thúc khi socket đóng). */
    public static synchronized void listen(final LocalSocket socket) {
        if (started || socket == null) {
            return;
        }
        started = true;
        Thread t = new Thread(new Runnable() {
            @Override
            public void run() {
                try {
                    DataInputStream in = new DataInputStream(socket.getInputStream());
                    Ln.w("CBCMD on K B");
                    int c;
                    while ((c = in.read()) >= 0) {
                        if (c == 'K') {
                            requestKey();
                        } else if (c == 'B') {
                            int bps = in.readInt();
                            if (bps < MIN_BPS) {
                                bps = MIN_BPS;
                            } else if (bps > MAX_BPS) {
                                bps = MAX_BPS;
                            }
                            bitRate = bps;
                            MediaCodec m = codec;
                            if (m != null) {
                                setBitRate(m, bps);
                            }
                        }
                    }
                } catch (IOException e) {
                    // socket đóng — máy chủ đã ngắt
                } catch (Throwable e) {
                    Ln.w("CBCMD stop " + e.getClass().getSimpleName());
                }
            }
        }, "cb-cmd");
        t.setDaemon(true);
        t.start();
    }

    private static void requestKey() {
        MediaCodec m = codec;
        if (m == null) {
            return;
        }
        try {
            Bundle b = new Bundle();
            b.putInt(MediaCodec.PARAMETER_KEY_REQUEST_SYNC_FRAME, 0);
            m.setParameters(b);
        } catch (Throwable e) {
            // bộ nén đang bật lại / đã dừng
        }
    }

    private static void setBitRate(MediaCodec m, int bps) {
        try {
            Bundle b = new Bundle();
            b.putInt(MediaCodec.PARAMETER_KEY_VIDEO_BITRATE, bps);
            m.setParameters(b);
        } catch (Throwable e) {
            // bộ nén đang bật lại / đã dừng — mức mới được áp ở lần cấu hình kế (bitRate(def))
        }
    }
}
