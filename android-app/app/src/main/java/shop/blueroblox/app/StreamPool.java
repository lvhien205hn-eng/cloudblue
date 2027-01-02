package shop.blueroblox.app;

import android.app.Activity;
import android.app.ActivityManager;
import android.app.Application;
import android.content.Context;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;

import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Iterator;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 04/12d · Bể giữ kết nối máy vừa rời (chỉ dùng trong tiến trình app):
 *  - Đậu (park) phiên điều khiển Cloud Phone đang sống khi khách chuyển máy / quay về danh sách / ra nền:
 *    tách màn hình (không giải mã), chuyển sang chế độ nhẹ (10 fps · 300 kbps), giữ PING + ACK, KHÔNG tự nối lại.
 *  - Hạn sống 5 phút từ lúc đậu, tối đa 3 máy (quá thì đóng máy đậu lâu nhất bằng BYE), quét định kỳ mỗi 15 giây.
 *  - Mở lại đúng máy trong hạn → nhận lại ngay (adopt), bỏ màn "Đang kết nối…".
 *  - Thoát hẳn app (Back từ màn chính / vuốt tắt app) → closeAll() gửi BYE toàn bộ.
 */
final class StreamPool {
    static final long TTL_MS = 5 * 60_000L;                  // 5 phút
    static final int MAX_PARKED = 3;                         // tối đa 3 máy đậu cùng lúc
    static final long SWEEP_MS = 15_000L;                    // quét máy hết hạn / chết mỗi 15 giây
    static final String PREF_KEY = "keep_alive";             // lưu chung SharedPreferences("control") với swr_on

    static final class Entry {
        final String id;
        final StreamClient client;
        final long parkedAt;
        final JSONObject ep;
        final JSONObject welcome;
        final boolean direct;
        final int w, h;
        final String quality;
        final JSONObject phoneMeta;

        Entry(String id, StreamClient client, long parkedAt, JSONObject ep, JSONObject welcome,
              boolean direct, int w, int h, String quality, JSONObject phoneMeta) {
            this.id = id;
            this.client = client;
            this.parkedAt = parkedAt;
            this.ep = ep;
            this.welcome = welcome;
            this.direct = direct;
            this.w = w;
            this.h = h;
            this.quality = quality;
            this.phoneMeta = phoneMeta;
        }
    }

    private static final Handler MAIN = new Handler(Looper.getMainLooper());
    private static final LinkedHashMap<String, Entry> POOL = new LinkedHashMap<>();
    private static final Runnable SWEEP_TASK = StreamPool::sweep;
    private static volatile Context app;
    private static boolean inited = false;
    private static int startedCount = 0;

    private StreamPool() { }

    static boolean isEnabled(Context c) {
        if (c == null) return true;
        return c.getApplicationContext().getSharedPreferences("control", Context.MODE_PRIVATE).getBoolean(PREF_KEY, true);
    }

    static void setEnabled(Context c, boolean on) {
        if (c != null) {
            c.getApplicationContext().getSharedPreferences("control", Context.MODE_PRIVATE)
                    .edit().putBoolean(PREF_KEY, on).apply();
        }
        if (!on) closeAll();
    }

    /* 02/01/2027 · Đổi biểu tượng làm Android dọn cả app khỏi màn hình. Trước đây bộ đếm chỉ bắt đầu ở MainActivity nên vừa đăng nhập xong
       (màn đăng nhập đóng lại) là bị tính « app đã ra nền » → app văng ra màn hình chính đúng lúc khách vừa vào. Giờ: đếm từ màn đăng nhập,
       chờ app ở nền đủ 2 giây, hỏi lại hệ thống lần nữa rồi mới đổi. */
    private static final long DOI_LOGO_MS = 2000;
    /** Khách vừa sang trình duyệt chọn Gmail / đọc chính sách rồi quay lại ngay → lần rời app này không đổi biểu tượng. */
    static volatile boolean giuLogo = false;
    private static final Runnable DOI_LOGO = () -> { if (app != null && startedCount == 0 && !giuLogo && !dangHien()) NoelIcon.apply(app); };

    /** Gọi khi app vừa ra nền: 2 giây sau vẫn ở nền thì mới đổi biểu tượng. */
    static void doiLogoSau() {
        MAIN.removeCallbacks(DOI_LOGO);
        MAIN.postDelayed(DOI_LOGO, DOI_LOGO_MS);
    }

    /** true = app đang có màn hình ở trước mặt khách. */
    private static boolean dangHien() {
        try {
            ActivityManager.RunningAppProcessInfo s = new ActivityManager.RunningAppProcessInfo();
            ActivityManager.getMyMemoryState(s);
            return s.importance == ActivityManager.RunningAppProcessInfo.IMPORTANCE_FOREGROUND;
        } catch (Exception e) { return true; }
    }

    /** 04/12d · Đăng ký 1 lần theo dõi số Activity đang hiện để bật/tắt KeepService khi app ra nền / quay lại. */
    static synchronized void init(Context c) {
        if (c == null) return;
        app = c.getApplicationContext();
        if (inited) return;
        if (!(app instanceof Application)) return;
        inited = true;
        ((Application) app).registerActivityLifecycleCallbacks(new Application.ActivityLifecycleCallbacks() {
            @Override public void onActivityCreated(Activity a, Bundle b) { }

            @Override public void onActivityStarted(Activity a) {
                startedCount++;
                MAIN.removeCallbacks(DOI_LOGO);
                KeepService.stop(app);
                sweep();
            }

            @Override public void onActivityResumed(Activity a) { }
            @Override public void onActivityPaused(Activity a) { }

            @Override public void onActivityStopped(Activity a) {
                startedCount = Math.max(0, startedCount - 1);
                if (startedCount == 0 && !a.isChangingConfigurations()) {
                    sweep();
                    if (size() > 0) KeepService.start(app);
                    doiLogoSau();                       // 07/12 · 🎄 cả app đã ra nền → đổi logo theo công tắc Noel / Tết (không chen lúc đang dùng)
                }
            }

            @Override public void onActivitySaveInstanceState(Activity a, Bundle b) { }
            @Override public void onActivityDestroyed(Activity a) { }
        });
    }

    static boolean park(Context c, String id, StreamClient client) {
        return park(c, id, client, null);
    }

    /** 04/12d · Đậu 1 phiên Cloud Phone đang sống vào bể (chế độ nhẹ 10 fps / 300 kbps, không tự nối lại). */
    static boolean park(Context c, String id, StreamClient client, JSONObject phoneMeta) {
        init(c);
        if (id == null || id.isEmpty() || client == null) return false;
        if (c != null && !isEnabled(c)) return false;
        if (client.isPc() || !client.isLive()) return false;

        client.setVideoSink(null);
        client.setParked(true);
        client.setListener(parkedListener(id, client));
        client.limit(10, 300);

        Entry entry = new Entry(id, client, SystemClock.elapsedRealtime(),
                client.lastEndpoint(), client.lastWelcome(), client.lastDirect(),
                client.lastWidth(), client.lastHeight(), client.quality(), phoneMeta);

        List<StreamClient> evict = new ArrayList<>();
        int count;
        synchronized (POOL) {
            Entry prev = POOL.remove(id);
            if (prev != null && prev.client != client) evict.add(prev.client);
            POOL.put(id, entry);
            while (POOL.size() > MAX_PARKED) {
                Iterator<Map.Entry<String, Entry>> it = POOL.entrySet().iterator();
                if (!it.hasNext()) break;
                Entry oldest = it.next().getValue();
                it.remove();
                if (oldest != null && oldest.client != client) evict.add(oldest.client);
            }
            count = POOL.size();
        }
        for (StreamClient old : evict) old.close();
        scheduleSweep(count > 0);
        syncService(count);
        return true;
    }

    /** 04/12d · Xem nhanh thông tin máy đã đậu (không gỡ khỏi bể) để load() bỏ qua màn "Đang mở máy…". */
    static Entry peek(String id) {
        if (id == null || id.isEmpty()) return null;
        sweep();
        long now = SystemClock.elapsedRealtime();
        synchronized (POOL) {
            Entry e = POOL.get(id);
            if (e == null) return null;
            if (now - e.parkedAt >= TTL_MS || !e.client.isLive()) return null;
            return e;
        }
    }

    /** 04/12d · Lấy lại phiên đang đậu cho máy id (gỡ khỏi bể). Trả null nếu không có / đã hết hạn / đã mất kết nối. */
    static Entry take(String id) {
        if (id == null || id.isEmpty()) return null;
        sweep();
        Entry e;
        int count;
        synchronized (POOL) {
            e = POOL.remove(id);
            count = POOL.size();
        }
        scheduleSweep(count > 0);
        if (count == 0) KeepService.stop(app);
        if (e == null) return null;
        long age = SystemClock.elapsedRealtime() - e.parkedAt;
        if (age >= TTL_MS || !e.client.isLive()) {
            e.client.close();
            return null;
        }
        return e;
    }

    /** 04/12d · Đóng và xoá riêng 1 máy khỏi bể (dùng khi khách bấm tải lại / khởi động lại máy). */
    static void drop(String id) {
        if (id == null || id.isEmpty()) return;
        Entry e;
        int count;
        synchronized (POOL) {
            e = POOL.remove(id);
            count = POOL.size();
        }
        if (e != null) e.client.close();
        scheduleSweep(count > 0);
        syncService(count);
    }

    /** 04/12d · Quét định kỳ (15 giây): đóng mọi phiên quá 5 phút hoặc đã đứt. */
    static void sweep() {
        long now = SystemClock.elapsedRealtime();
        List<StreamClient> dead = new ArrayList<>();
        int count;
        synchronized (POOL) {
            Iterator<Map.Entry<String, Entry>> it = POOL.entrySet().iterator();
            while (it.hasNext()) {
                Entry e = it.next().getValue();
                if (e == null || now - e.parkedAt >= TTL_MS || !e.client.isLive()) {
                    it.remove();
                    if (e != null) dead.add(e.client);
                }
            }
            count = POOL.size();
        }
        for (StreamClient c : dead) c.close();
        scheduleSweep(count > 0);
        if (!dead.isEmpty() || count == 0) syncService(count);
    }

    /** 04/12d · Đóng toàn bộ phiên đang đậu (gửi BYE) — gọi khi thoát hẳn app, tắt công tắc, hoặc bấm "Tắt" trên thông báo. */
    static void closeAll() {
        List<StreamClient> all = new ArrayList<>();
        synchronized (POOL) {
            for (Entry e : POOL.values()) if (e != null) all.add(e.client);
            POOL.clear();
        }
        MAIN.removeCallbacks(SWEEP_TASK);
        for (StreamClient c : all) c.close();
        KeepService.stop(app);
    }

    static int size() {
        synchronized (POOL) { return POOL.size(); }
    }

    private static void scheduleSweep(boolean active) {
        MAIN.removeCallbacks(SWEEP_TASK);
        if (active) MAIN.postDelayed(SWEEP_TASK, SWEEP_MS);
    }

    private static void syncService(int count) {
        Context c = app;
        if (c == null) return;
        if (count <= 0) KeepService.stop(c);
        else if (startedCount == 0) KeepService.start(c);
    }

    /** 04/12d · Listener im lặng cho phiên đậu: bị KICKED / lỗi / đứt mạng → xoá khỏi bể trong im lặng, KHÔNG báo khách, KHÔNG nối lại. */
    private static StreamClient.Listener parkedListener(final String id, final StreamClient cli) {
        return new StreamClient.Listener() {
            @Override public void onConnecting(int attempt, String why) { }
            @Override public void onEndpoint(JSONObject ep) { }
            @Override public void onWelcome(JSONObject welcome, boolean direct) { }
            @Override public void onClipboard(String text) { }
            @Override public void onStats(int fps, int kbps, int pingMs, boolean direct, JSONObject server) { }
            @Override public void onProblem(String code, String msg) { }

            @Override public void onStopped(String code, String msg) {
                int count;
                synchronized (POOL) {
                    Entry cur = POOL.get(id);
                    if (cur != null && cur.client == cli) POOL.remove(id);
                    count = POOL.size();
                }
                cli.close();
                scheduleSweep(count > 0);
                syncService(count);
            }
        };
    }
}
