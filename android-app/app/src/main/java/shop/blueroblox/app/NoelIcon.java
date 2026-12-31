package shop.blueroblox.app;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.PackageManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Locale;
import java.util.TimeZone;

/** 07/12 · 🎄 + 26/12 · 🧧 Logo app Noel và Tết đi theo công tắc trên web (settings.data xmas_* và tet_*; Tết ưu tiên hơn Noel).
 *  Biểu tượng ngoài màn hình chính = 3 activity-alias của LoginScreen: .LoginActivity (logo thường, bật sẵn, giữ tên cũ), .HomeNoel (logo Noel, tắt sẵn) và .HomeTet (logo Tết, tắt sẵn).
 *  Đọc công tắc khi mở danh sách máy hoặc màn đăng nhập (nhớ 10 phút); chỉ đổi biểu tượng lúc khách rời app (onStop) để không chen ngang lúc đang dùng.
 *  Máy cloud (máy chủ đã ẩn app: cả 3 biểu tượng đều tắt) → không đụng gì. */
final class NoelIcon {
    private NoelIcon() { }

    /** 0 = logo thường, 1 = Noel, 2 = Tết. */
    static volatile Integer want = null;
    static volatile long at = 0;

    private static final String P = LoginScreen.class.getPackage().getName();

    /** Lõi dùng chung cho Noel và Tết: bật khi on = "true", chưa quá ngày tự tắt (hết ngày đó giờ VN GMT+07:00), và admin không tắt riêng phần logo ("false"). */
    static boolean logoOn(String on, String until, String logo, long nowMs) {
        if (on == null || !"true".equalsIgnoreCase(on.trim())) return false;
        if (logo != null && "false".equalsIgnoreCase(logo.trim())) return false;
        String u = until == null ? "" : until.trim();
        if (!u.isEmpty()) {
            if (!u.matches("\\d{4}-\\d{2}-\\d{2}")) return false;
            try {
                SimpleDateFormat f = new SimpleDateFormat("yyyy-MM-dd", Locale.US);
                f.setTimeZone(TimeZone.getTimeZone("GMT+07:00"));
                f.setLenient(false);
                long end = f.parse(u).getTime() + 86_400_000L;
                if (nowMs >= end) return false;
            } catch (Exception e) { return false; }
        }
        return true;
    }

    /** row = {"on","until","logo"} dạng chữ (lấy bằng ->>). */
    static boolean logoOn(JSONObject row, long nowMs) {
        if (row == null) return false;
        return logoOn(
            row.isNull("on") ? null : row.optString("on", ""),
            row.isNull("until") ? null : row.optString("until", ""),
            row.isNull("logo") ? null : row.optString("logo", ""),
            nowMs
        );
    }

    /** row = {"ton","tuntil","tlogo"} dạng chữ (lấy bằng ->>). */
    static boolean tetOn(JSONObject row, long nowMs) {
        if (row == null) return false;
        return logoOn(
            row.isNull("ton") ? null : row.optString("ton", ""),
            row.isNull("tuntil") ? null : row.optString("tuntil", ""),
            row.isNull("tlogo") ? null : row.optString("tlogo", ""),
            nowMs
        );
    }

    /** Gọi ở luồng nền. Lỗi mạng → giữ nguyên (không đổi biểu tượng). */
    static void fetch(boolean force) {
        long now = System.currentTimeMillis();
        if (!force && at > 0 && now - at < 10 * 60_000L) return;
        try {
            String q = "settings?id=eq.1&select=on:data->>xmas_on,until:data->>xmas_until,logo:data->>xmas_logo,ton:data->>tet_on,tuntil:data->>tet_until,tlogo:data->>tet_logo";
            Object r = Api.loggedIn() ? Api.get(q) : Api.getPublic(q);
            JSONObject row = r instanceof JSONArray ? ((JSONArray) r).optJSONObject(0) : null;
            if (row != null) { want = tetOn(row, now) ? 2 : (logoOn(row, now) ? 1 : 0); at = now; }
        } catch (Exception ignored) { }
    }

    static void load() {
        if (at > 0 && System.currentTimeMillis() - at < 10 * 60_000L) return;
        Api.bg(() -> { fetch(false); return Boolean.TRUE; }, r -> { }, m -> { });
    }

    /** Đặt đúng biểu tượng theo công tắc (gọi lúc cả app đã ra nền). Bật biểu tượng mới TRƯỚC rồi mới tắt các cái kia → không lúc nào mất hẳn biểu tượng. */
    static void apply(Context c) {
        try {
            Integer w = want;
            if (w == null || c == null) return;
            int target = w;
            if (target < 0 || target > 2) return;
            PackageManager pm = c.getPackageManager();
            String pkg = c.getPackageName();
            ComponentName home = new ComponentName(pkg, P + ".LoginActivity");                                       // alias logo thường
            ComponentName noel = new ComponentName(pkg, P + ".HomeNoel");                                            // alias logo Noel
            ComponentName tet  = new ComponentName(pkg, P + ".HomeTet");                                             // alias logo Tết
            boolean homeOn = pm.getComponentEnabledSetting(home) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED; // mặc định (manifest) = bật
            boolean noelOn = pm.getComponentEnabledSetting(noel) == PackageManager.COMPONENT_ENABLED_STATE_ENABLED;  // mặc định (manifest) = tắt
            boolean tetOn  = pm.getComponentEnabledSetting(tet)  == PackageManager.COMPONENT_ENABLED_STATE_ENABLED;  // mặc định (manifest) = tắt
            if (!homeOn && !noelOn && !tetOn) return;                                // máy cloud: máy chủ đã ẩn app → không đụng
            boolean wantHome = target == 0, wantNoel = target == 1, wantTet = target == 2;
            if (homeOn == wantHome && noelOn == wantNoel && tetOn == wantTet) return;
            int k = PackageManager.DONT_KILL_APP;
            if (wantTet) {
                pm.setComponentEnabledSetting(tet,  PackageManager.COMPONENT_ENABLED_STATE_ENABLED,  k);
                pm.setComponentEnabledSetting(home, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, k);
                pm.setComponentEnabledSetting(noel, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,  k);
            } else if (wantNoel) {
                pm.setComponentEnabledSetting(noel, PackageManager.COMPONENT_ENABLED_STATE_ENABLED,  k);
                pm.setComponentEnabledSetting(home, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, k);
                pm.setComponentEnabledSetting(tet,  PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,  k);
            } else {
                pm.setComponentEnabledSetting(home, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,  k);
                pm.setComponentEnabledSetting(noel, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,  k);
                pm.setComponentEnabledSetting(tet,  PackageManager.COMPONENT_ENABLED_STATE_DEFAULT,  k);
            }
        } catch (Exception ignored) { }
    }
}
