package shop.blueroblox.app;

import android.content.ComponentName;
import android.content.Context;
import android.content.pm.PackageManager;

import org.json.JSONArray;
import org.json.JSONObject;

import java.text.SimpleDateFormat;
import java.util.Locale;
import java.util.TimeZone;

/** 07/12 · 🎄 Logo app Noel đi theo công tắc Noel của web (⚙️ Cài đặt › 🎄 Noel: settings.data noel_on · noel_until · noel_logo).
 *  Biểu tượng ngoài màn hình chính = 2 activity-alias của LoginActivity: .Home (logo thường, bật sẵn) và .HomeNoel (logo Noel, tắt sẵn).
 *  Đọc công tắc khi mở danh sách máy (nhớ 10 phút); chỉ đổi biểu tượng lúc khách rời app (onStop) để không chen ngang lúc đang dùng.
 *  Máy cloud (máy chủ đã ẩn app: tắt LoginActivity hoặc tắt cả 2 biểu tượng) → không đụng gì. */
final class NoelIcon {
    private NoelIcon() { }

    static volatile Boolean want = null;
    static volatile long at = 0;

    private static final String P = LoginActivity.class.getPackage().getName();

    /** row = {"on","until","logo"} dạng chữ (lấy bằng ->>). Bật khi công tắc bật, chưa quá ngày tự tắt (hết ngày đó giờ VN), admin không tắt riêng phần logo. */
    static boolean logoOn(JSONObject row, long nowMs) {
        if (row == null) return false;
        if (row.isNull("on") || !"true".equalsIgnoreCase(row.optString("on", "").trim())) return false;
        if (!row.isNull("logo") && "false".equalsIgnoreCase(row.optString("logo", "").trim())) return false;
        String u = row.isNull("until") ? "" : row.optString("until", "").trim();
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

    /** Gọi ở luồng nền. Lỗi mạng → giữ nguyên (không đổi biểu tượng). */
    static void fetch(boolean force) {
        long now = System.currentTimeMillis();
        if (!force && at > 0 && now - at < 10 * 60_000L) return;
        try {
            Object r = Api.get("settings?id=eq.1&select=on:data->>noel_on,until:data->>noel_until,logo:data->>noel_logo");
            JSONObject row = r instanceof JSONArray ? ((JSONArray) r).optJSONObject(0) : null;
            if (row != null) { want = logoOn(row, now); at = now; }
        } catch (Exception ignored) { }
    }

    static void load() {
        if (at > 0 && System.currentTimeMillis() - at < 10 * 60_000L) return;
        Api.bg(() -> { fetch(false); return Boolean.TRUE; }, r -> { }, m -> { });
    }

    /** Đặt đúng biểu tượng theo công tắc (gọi lúc khách rời app). Bật biểu tượng mới TRƯỚC rồi mới tắt cái cũ → không lúc nào mất hẳn biểu tượng. */
    static void apply(Context c) {
        Boolean w = want;
        if (w == null || c == null) return;
        try {
            PackageManager pm = c.getPackageManager();
            String pkg = c.getPackageName();
            ComponentName login = new ComponentName(pkg, P + ".LoginActivity");
            ComponentName home = new ComponentName(pkg, P + ".Home");
            ComponentName noel = new ComponentName(pkg, P + ".HomeNoel");
            if (pm.getComponentEnabledSetting(login) == PackageManager.COMPONENT_ENABLED_STATE_DISABLED) return;      // máy cloud: máy chủ ẩn app
            boolean homeOn = pm.getComponentEnabledSetting(home) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED;  // mặc định (manifest) = bật
            boolean noelOn = pm.getComponentEnabledSetting(noel) == PackageManager.COMPONENT_ENABLED_STATE_ENABLED;   // mặc định (manifest) = tắt
            if (!homeOn && !noelOn) return;                                                                          // máy chủ đã ẩn cả 2
            if (noelOn == w && homeOn == !w) return;
            int k = PackageManager.DONT_KILL_APP;
            if (w) {
                pm.setComponentEnabledSetting(noel, PackageManager.COMPONENT_ENABLED_STATE_ENABLED, k);
                pm.setComponentEnabledSetting(home, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, k);
            } else {
                pm.setComponentEnabledSetting(home, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT, k);
                pm.setComponentEnabledSetting(noel, PackageManager.COMPONENT_ENABLED_STATE_DEFAULT, k);
            }
        } catch (Exception ignored) { }
    }

    /** Máy cloud: máy chủ tắt LoginActivity để ẩn app → ẩn luôn 2 biểu tượng (bản máy chủ cũ chưa biết .Home / .HomeNoel). */
    static void hideIfHidden(Context c) {
        try {
            PackageManager pm = c.getPackageManager();
            String pkg = c.getPackageName();
            if (pm.getComponentEnabledSetting(new ComponentName(pkg, P + ".LoginActivity")) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED) return;
            for (String n : new String[]{".Home", ".HomeNoel"}) {
                ComponentName cn = new ComponentName(pkg, P + n);
                if (pm.getComponentEnabledSetting(cn) != PackageManager.COMPONENT_ENABLED_STATE_DISABLED)
                    pm.setComponentEnabledSetting(cn, PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP);
            }
        } catch (Exception ignored) { }
    }
}
