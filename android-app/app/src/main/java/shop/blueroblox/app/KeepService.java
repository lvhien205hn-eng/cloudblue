package shop.blueroblox.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.pm.ServiceInfo;
import android.graphics.drawable.Icon;
import android.os.Build;
import android.os.IBinder;

/**
 * 04/12d · Dịch vụ nền (foreground service kiểu dataSync) giữ kết nối các máy đang đậu trong StreamPool khi app ra nền,
 * tránh bộ đóng băng tiến trình của Android 12+ ngắt nhịp PING 2 giây.
 * Chỉ khai báo trong src/web/AndroidManifest.xml (bản web); bản CH Play không khai báo nên isDeclared() = false và tự bỏ qua.
 */
public class KeepService extends Service {
    private static final String CH = "keep_alive";
    private static final int NOTIF_ID = 4120;
    static final String ACTION_STOP = "shop.blueroblox.app.KEEP_STOP";

    private static volatile Boolean declared = null;

    /** 04/12d · Kiểm tra dịch vụ có được khai báo trong AndroidManifest không (bản web: có · bản CH Play: không). */
    static boolean isDeclared(Context c) {
        Boolean d = declared;
        if (d != null) return d;
        if (c == null) return false;
        boolean ok = false;
        try {
            PackageManager pm = c.getApplicationContext().getPackageManager();
            ok = pm != null && pm.resolveService(new Intent(c.getApplicationContext(), KeepService.class), 0) != null;
        } catch (Throwable ignored) { }
        declared = ok;
        return ok;
    }

    static void start(Context c) {
        if (c == null || !isDeclared(c)) return;
        if (StreamPool.size() <= 0) { stop(c); return; }
        Context app = c.getApplicationContext();
        Intent i = new Intent(app, KeepService.class);
        try {
            if (Build.VERSION.SDK_INT >= 26) app.startForegroundService(i);
            else app.startService(i);
        } catch (Throwable ignored) { }
    }

    static void stop(Context c) {
        if (c == null || !isDeclared(c)) return;
        Context app = c.getApplicationContext();
        try { app.stopService(new Intent(app, KeepService.class)); } catch (Throwable ignored) { }
    }

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        if (intent != null && ACTION_STOP.equals(intent.getAction())) {
            StreamPool.closeAll();
            stopSelf();
            return START_NOT_STICKY;
        }
        int n = StreamPool.size();
        showForeground(Math.max(1, n));
        if (n <= 0) stopSelf();
        return START_NOT_STICKY;
    }

    private void showForeground(int count) {
        try {
            Ui.loadLang(this);
            NotificationManager nm = (NotificationManager) getSystemService(Context.NOTIFICATION_SERVICE);
            if (Build.VERSION.SDK_INT >= 26 && nm != null && nm.getNotificationChannel(CH) == null) {
                NotificationChannel ch = new NotificationChannel(CH, Ui.L("Giữ kết nối máy", "Keep phones connected"), NotificationManager.IMPORTANCE_LOW);
                ch.setShowBadge(false);
                nm.createNotificationChannel(ch);
            }
            PendingIntent openPi = PendingIntent.getActivity(this, 0,
                    new Intent(this, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_SINGLE_TOP),
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            PendingIntent stopPi = PendingIntent.getService(this, 1,
                    new Intent(this, KeepService.class).setAction(ACTION_STOP),
                    PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
            String text = Ui.L("CloudBlue đang giữ kết nối " + count + " máy · tự tắt sau 5 phút",
                    "CloudBlue is keeping " + count + " phone(s) connected · auto-off after 5 min");
            Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(this, CH) : new Notification.Builder(this);
            b.setSmallIcon(R.drawable.ic_notify)
                    .setContentTitle("CloudBlue")
                    .setContentText(text)
                    .setStyle(new Notification.BigTextStyle().bigText(text))
                    .setOngoing(true)
                    .setContentIntent(openPi)
                    .addAction(new Notification.Action.Builder((Icon) null, Ui.L("Tắt", "Stop"), stopPi).build());
            Notification notif = b.build();
            if (Build.VERSION.SDK_INT >= 29) {
                startForeground(NOTIF_ID, notif, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
            } else {
                startForeground(NOTIF_ID, notif);
            }
        } catch (Throwable e) {
            stopSelf();
        }
    }

    @Override public void onTaskRemoved(Intent rootIntent) {
        StreamPool.closeAll();                                       // 04/12d · khách vuốt tắt app khỏi đa nhiệm → đóng hết phiên đậu
        stopSelf();
        super.onTaskRemoved(rootIntent);
    }

    @Override public void onTimeout(int startId) {
        StreamPool.closeAll();
        stopSelf();
    }

    @Override public void onTimeout(int startId, int fgsType) {
        StreamPool.closeAll();
        stopSelf();
    }

    @Override public void onDestroy() {
        try { stopForeground(STOP_FOREGROUND_REMOVE); } catch (Throwable ignored) { }
        super.onDestroy();
    }
}
