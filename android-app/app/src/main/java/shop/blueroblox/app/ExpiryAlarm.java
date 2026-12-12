package shop.blueroblox.app;

import android.app.AlarmManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.drawable.Icon;
import android.os.Build;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Nhắc khách khi máy sắp hết hạn — chạy cả khi app đang đóng (AlarmManager.setAndAllowWhileIdle).
 *  12/12a (#111 · SPEC VTX2 1.6): đủ 9 mốc 48h · 36h · 24h · 18h · 12h · 6h · 3h · 1h · 15 phút trước hạn (trước chỉ 24h + 1h).
 *  Nhiều máy tới CÙNG 1 mốc trong vòng 10 phút → gộp 1 thông báo. Nút "Gia hạn" mở app tới ĐÚNG máy (MainActivity extra "renew").
 *  Gồm Cloud Phone + Cloud thật (danh sách máy) và VPS GPU / VPS ảo hoá nếu app đã tải danh sách của chúng.
 *  Công tắc bật / tắt ở Tài khoản › Cài đặt giữ nguyên (prefs "expiry" › "on"). */
public class ExpiryAlarm extends BroadcastReceiver {
    private static final String CH = "expiry";
    static final long HOUR = 3600000L;
    /** Các mốc nhắc (ms trước lúc hết hạn) — đúng thứ tự SPEC 1.6. */
    static final long[] MARKS = {48 * HOUR, 36 * HOUR, 24 * HOUR, 18 * HOUR, 12 * HOUR, 6 * HOUR, 3 * HOUR, HOUR, 15 * 60000L};
    static final String[][] MARK_TXT = {{"48 giờ", "48 hours"}, {"36 giờ", "36 hours"}, {"24 giờ", "24 hours"}, {"18 giờ", "18 hours"},
            {"12 giờ", "12 hours"}, {"6 giờ", "6 hours"}, {"3 giờ", "3 hours"}, {"1 giờ", "1 hour"}, {"15 phút", "15 minutes"}};
    /** Cùng mốc, lệch nhau không quá 10 phút → chung 1 thông báo. */
    static final long GROUP_MS = 10 * 60000L;
    /** Tối đa số lịch nhắc đặt cùng lúc (máy Samsung giới hạn 500 / app) — ưu tiên mốc gần nhất. */
    static final int MAX_ALARMS = 96;

    private static SharedPreferences p(Context c) { return c.getSharedPreferences("expiry", Context.MODE_PRIVATE); }
    public static boolean enabled(Context c) { return p(c).getBoolean("on", true); }
    public static void setEnabled(Context c, boolean on) { p(c).edit().putBoolean("on", on).apply(); }

    private static PendingIntent pi(Context c, int code, Intent i) {
        return PendingIntent.getBroadcast(c, code, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    public static void cancelAll(Context c) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        Set<String> old = p(c).getStringSet("codes", new HashSet<>());
        for (String s : old) {
            try { am.cancel(pi(c, Integer.parseInt(s), new Intent(c, ExpiryAlarm.class))); } catch (Exception ignored) { }
        }
        p(c).edit().putStringSet("codes", new HashSet<>()).remove("sig").apply();
    }

    /** 1 máy cần nhắc: khoá mở đúng máy (mã Cloud Phone · "pc:<mã máy PC>" · "vm:<mã VPS ảo hoá>") · tên · lúc hết hạn. */
    static final class Due {
        final String key, name; final long exp;
        Due(String key, String name, long exp) { this.key = key; this.name = name; this.exp = exp; }
    }

    /** Các máy còn hạn (chưa quá giờ) — Cloud Phone / Cloud thật từ danh sách máy + VPS GPU / VPS ảo hoá đã tải trong app. */
    static List<Due> dues(JSONArray phones, long now) {
        List<Due> out = new ArrayList<>();
        for (int i = 0; phones != null && i < phones.length(); i++) {
            JSONObject ph = phones.optJSONObject(i);
            if (ph == null || !"active".equals(ph.optString("status")) || ph.optBoolean("shared", false)) continue;
            long exp = MainActivity.parseTime(ph.optString("expires_at"));
            if (exp > now) out.add(new Due(ph.optString("id"), ph.optString("name", Ui.L("Máy", "Phone")), exp));
        }
        try {
            for (JSONObject x : PcVps.gridItems()) {                         // VPS GPU đang thuê (đã giao máy)
                JSONObject pc = x.optJSONObject("pc");
                long exp = MainActivity.parseTime(x.optString("until", ""));
                if (pc == null || exp <= now) continue;
                String lb = x.optString("label", "").trim();
                out.add(new Due("pc:" + pc.optString("id"), !lb.isEmpty() && !"null".equals(lb) ? lb : pc.optString("name", "VPS GPU"), exp));
            }
            JSONArray vm = VmNvme.items();                                     // VPS ảo hoá
            for (int i = 0; i < vm.length(); i++) {
                JSONObject v = vm.optJSONObject(i);
                if (v == null || v.optBoolean("expired")) continue;
                long exp = MainActivity.parseTime(v.optString("until", ""));
                if (exp > now) out.add(new Due("vm:" + v.optString("id"), VmNvme.name(v), exp));
            }
        } catch (Exception ignored) { }
        return out;
    }

    /** Đặt lại lịch nhắc theo danh sách máy mới nhất (gọi mỗi lần tải lại — lịch không đổi thì giữ nguyên, không đặt lại). */
    public static void schedule(Context c, JSONArray phones) {
        if (!enabled(c) || phones == null) { cancelAll(c); return; }
        long now = System.currentTimeMillis();
        List<Due> ds = dues(phones, now);
        // mỗi (máy, mốc) chưa tới giờ → 1 mục; xếp theo mốc rồi theo giờ → gom các máy cùng mốc gần nhau
        List<long[]> hits = new ArrayList<>();                                  // {mốc, lúc nhắc, chỉ số máy}
        for (int j = 0; j < ds.size(); j++)
            for (int k = 0; k < MARKS.length; k++) {
                long at = ds.get(j).exp - MARKS[k];
                if (at > now) hits.add(new long[]{k, at, j});
            }
        Collections.sort(hits, (a, b) -> a[0] != b[0] ? Long.compare(a[0], b[0]) : Long.compare(a[1], b[1]));
        List<List<long[]>> groups = new ArrayList<>();
        List<long[]> cur = null;
        for (long[] x : hits) {
            if (cur == null || cur.get(0)[0] != x[0] || x[1] - cur.get(0)[1] > GROUP_MS) { cur = new ArrayList<>(); groups.add(cur); }
            cur.add(x);
        }
        Collections.sort(groups, (a, b) -> Long.compare(a.get(0)[1], b.get(0)[1]));
        if (groups.size() > MAX_ALARMS) groups = new ArrayList<>(groups.subList(0, MAX_ALARMS));
        StringBuilder sig = new StringBuilder();
        for (List<long[]> g : groups) {
            sig.append(g.get(0)[0]).append('@').append(g.get(0)[1]);
            for (long[] x : g) sig.append(',').append(ds.get((int) x[2]).key).append('=').append(ds.get((int) x[2]).exp);
            sig.append(';');
        }
        String s = Ui.vi() + "|" + sig;
        if (s.equals(p(c).getString("sig", null))) return;                    // không có gì đổi → giữ lịch đang đặt
        cancelAll(c);
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        if (am == null) return;
        Set<String> codes = new HashSet<>();
        for (List<long[]> g : groups) {
            int k = (int) g.get(0)[0], n = g.size();
            String[] keys = new String[n], names = new String[n];
            long[] exps = new long[n];
            StringBuilder id = new StringBuilder("exp|").append(k);
            for (int q = 0; q < n; q++) {
                Due d = ds.get((int) g.get(q)[2]);
                keys[q] = d.key; names[q] = d.name; exps[q] = d.exp;
                id.append('|').append(d.key);
            }
            int code = id.toString().hashCode();
            while (codes.contains(String.valueOf(code))) code++;
            Intent i = new Intent(c, ExpiryAlarm.class).putExtra("code", code).putExtra("k", k)
                    .putExtra("keys", keys).putExtra("names", names).putExtra("exps", exps);
            try {
                am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, g.get(0)[1], pi(c, code, i));
                codes.add(String.valueOf(code));
            } catch (Exception ignored) { }
        }
        p(c).edit().putStringSet("codes", codes).putString("sig", s).apply();
    }

    /** Mở app: renew = khoá máy cần gia hạn (null = chỉ mở Trang chủ, nơi có thanh cảnh báo hết hạn). */
    private static PendingIntent open(Context c, int req, String renew) {
        Intent i = new Intent(c, MainActivity.class).putExtra("tab", MainActivity.T_HOME)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        if (renew != null) i.putExtra("renew", renew);
        return PendingIntent.getActivity(c, req, i, PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    @Override
    public void onReceive(Context c, Intent i) {
        Ui.loadLang(c);                                                  // 16/11c: app đang đóng → lấy ngôn ngữ khách đã chọn
        if (!enabled(c)) return;                                         // khách vừa tắt nhắc (lịch cũ còn sót) → thôi
        NotificationManager nm = (NotificationManager) c.getSystemService(Context.NOTIFICATION_SERVICE);
        if (nm == null) return;
        if (Build.VERSION.SDK_INT >= 26 && nm.getNotificationChannel(CH) == null)
            nm.createNotificationChannel(new NotificationChannel(CH, Ui.L("Nhắc hết hạn máy", "Expiry reminders"), NotificationManager.IMPORTANCE_HIGH));
        int code = i.getIntExtra("code", 1), k = i.getIntExtra("k", -1);
        String[] keys = i.getStringArrayExtra("keys"), names = i.getStringArrayExtra("names");
        long[] exps = i.getLongArrayExtra("exps");
        String title, text;
        List<Integer> live = new ArrayList<>();
        long now = System.currentTimeMillis();
        if (keys != null && names != null && exps != null)
            for (int j = 0; j < keys.length && j < names.length && j < exps.length; j++) if (exps[j] > now) live.add(j);
        if (live.isEmpty()) {                                            // lịch của bản cũ (chỉ có chữ) hoặc máy đã quá hạn
            title = i.getStringExtra("title");
            text = i.getStringExtra("text");
            if (title == null || text == null) return;
        } else {
            String mark = k >= 0 && k < MARK_TXT.length ? Ui.L(MARK_TXT[k][0], MARK_TXT[k][1]) : MainActivity.left(exps[live.get(0)]);
            int n = live.size();
            if (n == 1) {
                int j = live.get(0);
                title = "⏰ " + names[j] + Ui.L(" — còn " + mark + " là hết hạn", " — expires in " + mark);
                text = Ui.L("Hết hạn lúc " + MainActivity.fdate(exps[j]) + ". Gia hạn ngay để giữ máy và dữ liệu.",
                        "Expires at " + MainActivity.fdate(exps[j]) + ". Renew now to keep your machine and data.");
            } else {
                title = "⏰ " + Ui.L(n + " máy còn " + mark + " là hết hạn", n + " machines expire in " + mark);
                StringBuilder b = new StringBuilder();
                for (int j : live) b.append("• ").append(names[j]).append(Ui.L(" — hết hạn ", " — expires ")).append(MainActivity.fdate(exps[j])).append('\n');
                b.append(Ui.L("Gia hạn ngay để giữ máy và dữ liệu.", "Renew now to keep your machines and data."));
                text = b.toString();
            }
        }
        Notification.Builder b = Build.VERSION.SDK_INT >= 26 ? new Notification.Builder(c, CH) : new Notification.Builder(c);
        b.setSmallIcon(R.drawable.ic_notify)
                .setContentTitle(title)
                .setContentText(text)
                .setStyle(new Notification.BigTextStyle().bigText(text))
                .setAutoCancel(true)
                .setContentIntent(open(c, code * 8, live.size() == 1 ? keys[live.get(0)] : null));
        for (int a = 0; a < live.size() && a < 3; a++) {               // nút "Gia hạn" mở đúng máy (tối đa 3 nút / thông báo)
            int j = live.get(a);
            String nm1 = names[j] == null ? "" : names[j].trim();
            if (nm1.length() > 14) nm1 = nm1.substring(0, 13) + "…";
            String label = live.size() == 1 ? Ui.L("Gia hạn", "Renew") : Ui.L("Gia hạn ", "Renew ") + nm1;
            try {
                b.addAction(new Notification.Action.Builder(Icon.createWithResource(c, R.drawable.ic_notify), label, open(c, code * 8 + 1 + a, keys[j])).build());
            } catch (Exception ignored) { }
        }
        try { nm.notify(code, b.build()); } catch (SecurityException ignored) { }
    }
}
