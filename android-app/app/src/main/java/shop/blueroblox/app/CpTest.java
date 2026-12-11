package shop.blueroblox.app;

import org.json.JSONObject;

/** 11/12d · 🧪 Gói test Cloud Phone (settings.data.cp_test · bật khi settings.data.cp_test_v >= 94 · SQL v94).
 *  Hàm thuần không đụng View; giá cố định cả gói (máy chủ cloudphone_order_test tự tính lại). */
final class CpTest {
    private CpTest() { }

    /** Thời điểm đọc settings gần nhất (ms) — mở tab Thuê máy sau > 60 giây sẽ đọc nền lại. */
    static volatile long at = 0;

    private static double num(Object o) {
        if (o == null || o == JSONObject.NULL || o instanceof Boolean) return Double.NaN;
        if (o instanceof Number) {
            double d = ((Number) o).doubleValue();
            return Double.isFinite(d) ? d : Double.NaN;
        }
        if (o instanceof String) {
            String s = ((String) o).trim();
            if (s.isEmpty()) return Double.NaN;
            try {
                double d = Double.parseDouble(s);
                return Double.isFinite(d) ? d : Double.NaN;
            } catch (Exception e) { return Double.NaN; }
        }
        return Double.NaN;
    }

    private static String str(JSONObject c, String k) {
        if (c == null || c.isNull(k)) return "";
        Object o = c.opt(k);
        return o == null || o == JSONObject.NULL ? "" : String.valueOf(o).trim();
    }

    static JSONObject cfg(JSONObject site) {
        JSONObject c = site == null ? null : site.optJSONObject("cp_test");
        return c != null ? c : new JSONObject();
    }

    static boolean ready(JSONObject site) {
        double v = site == null ? Double.NaN : num(site.opt("cp_test_v"));
        return !Double.isNaN(v) && v >= 94;
    }

    static boolean ok(JSONObject c) {
        if (c == null) return false;
        double d = num(c.opt("days")), r = num(c.opt("ram")), u = num(c.opt("cpu")), p = num(c.opt("price"));
        return d >= 1 && d <= 365 && r >= 1 && u >= 1 && p >= 0;
    }

    static boolean live(JSONObject site) {
        if (!ready(site)) return false;
        JSONObject c = cfg(site);
        return Boolean.TRUE.equals(c.opt("on")) && ok(c);
    }

    static String name(JSONObject c) {
        String s = str(c, "name");
        return s.isEmpty() ? Ui.L("Gói test", "Test plan") : s;
    }

    static String note(JSONObject c) {
        String vi = str(c, "note"), en = str(c, "note_en");
        return Ui.vi() ? vi : (en.isEmpty() ? vi : en);
    }

    static String sum(JSONObject c) {
        int d = days(c), r = ram(c), u = cpu(c);
        return d + Ui.L(" ngày", " day(s)") + " · " + r + "GB RAM · " + u + Ui.L(" nhân", " cores");
    }

    static long price(JSONObject c) {
        double p = c == null ? Double.NaN : num(c.opt("price"));
        return Double.isNaN(p) || p <= 0 ? 0L : (long) Math.floor(p);
    }

    static int days(JSONObject c) {
        double v = c == null ? Double.NaN : num(c.opt("days"));
        return Double.isNaN(v) ? 0 : (int) Math.floor(v);
    }

    static int ram(JSONObject c) {
        double v = c == null ? Double.NaN : num(c.opt("ram"));
        return Double.isNaN(v) ? 0 : (int) Math.floor(v);
    }

    static int cpu(JSONObject c) {
        double v = c == null ? Double.NaN : num(c.opt("cpu"));
        return Double.isNaN(v) ? 0 : (int) Math.floor(v);
    }

    static String androidVer(JSONObject c) { return str(c, "android"); }

    static String sig(JSONObject site) {
        if (site == null) return "";
        return String.valueOf(site.opt("cp_test_v")) + "|" + String.valueOf(site.opt("cp_test"));
    }
}
