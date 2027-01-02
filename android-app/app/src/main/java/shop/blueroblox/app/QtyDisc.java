package shop.blueroblox.app;

import org.json.JSONArray;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/** 05/12 · G · Giảm giá theo số lượng (settings.data.qty_disc · bật khi settings.data.qty_disc_v >= 86).
 *  Tải từ settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v — nhớ 60 giây.
 *  Quy tắc: tối đa 5 bậc / khoá · q nguyên ≥ 2 (≤ 999999999, 07/12 bỏ trần 1000) · p nguyên 1–90 · sắp q tăng dần · trùng q giữ bậc sau. */
final class QtyDisc {
    private QtyDisc() { }

    static final class Tier {
        final int q, p;
        Tier(int q, int p) { this.q = q; this.p = p; }
    }

    static volatile JSONObject cfg = null;
    static volatile int ver = 0;
    static volatile long at = 0;

    /** 07/12 · 🎄 Giảm giá Noel (settings.data.xmas_sale · xmas_sale_pct · xmas_sale_until · xmas_sale_v — máy chủ trừ tiền từ SQL v91). */
    static volatile boolean xsOn = false;
    static volatile boolean xsNy = false;
    static volatile String xsP = "", xsUntil = "";
    static volatile double xsVer = 0;
    /** 02/01 · #172: SQL v128 (settings.data.xmas_sale_renew_v >= 128) — đợt giảm giá áp dụng cả gia hạn / nâng cấp / gói test. */
    static volatile double xsRnVer = 0;

    static boolean on() { return ver >= 86; }

    static String sig() { return ver + "|" + String.valueOf(cfg) + "|" + xs("cp") + "|" + (xsNy ? 1 : 0) + "|" + rnPct("cp"); }

    /** Tải cấu hình giảm giá (nhớ 60 giây). Gọi ở luồng nền. */
    static void fetch(boolean force) {
        if (!force && at > 0 && System.currentTimeMillis() - at < 60_000L) return;
        try {
            Object r = Api.get("settings?id=eq.1&select=q:data->qty_disc,v:data->qty_disc_v,xs:data->xmas_sale,xp:data->xmas_sale_pct,xu:data->xmas_sale_until,xv:data->xmas_sale_v,xb:data->xmas_sale_by,xr:data->xmas_sale_renew_v");
            JSONObject row = r instanceof JSONArray ? ((JSONArray) r).optJSONObject(0) : null;
            if (row != null) {
                cfg = row.optJSONObject("q");
                ver = row.optInt("v", 0);
                Object xs = row.opt("xs"), xp = row.opt("xp"), xu = row.opt("xu"), xv = row.opt("xv"), xb = row.opt("xb"), xr = row.opt("xr");
                xsOn = Boolean.TRUE.equals(xs);
                xsNy = "tet".equals(xb);
                xsP = xp == null || xp == JSONObject.NULL || xp instanceof Boolean ? ""
                        : (xp instanceof Number && ((Number) xp).doubleValue() == Math.floor(((Number) xp).doubleValue()) ? String.valueOf(((Number) xp).longValue()) : String.valueOf(xp));
                xsUntil = xu instanceof String ? (String) xu : "";
                xsVer = xv instanceof Number ? ((Number) xv).doubleValue() : (xv instanceof String ? parseD((String) xv) : 0);
                xsRnVer = xr instanceof Number ? ((Number) xr).doubleValue() : (xr instanceof String ? parseD((String) xr) : 0);
            }
            at = System.currentTimeMillis();
        } catch (Exception ignored) { }
    }

    static void load(Runnable done) {
        Api.bg(() -> { fetch(false); return Boolean.TRUE; }, r -> { if (done != null) done.run(); }, m -> { if (done != null) done.run(); });
    }

    private static double parseD(String s) { try { return Double.parseDouble(s.trim()); } catch (Exception e) { return 0; } }

    /** % giảm Noel (0 nếu tắt / máy chủ chưa có v91 / quá ngày). App chỉ bán cloud phone + máy thật → không có Clone. Quy tắc y hệt web + SQL v91. */
    static int xs(String key) {
        if ("clone".equals(key)) return 0;
        if (!xsOn || !(xsVer >= 91)) return 0;
        String u = xsUntil;
        if (u != null && u.matches("\\d{4}-\\d{2}-\\d{2}")) {
            try {
                java.text.SimpleDateFormat f = new java.text.SimpleDateFormat("yyyy-MM-dd HH:mm:ss", java.util.Locale.US);
                f.setTimeZone(java.util.TimeZone.getTimeZone("GMT+07:00"));
                java.util.Date end = f.parse(u + " 23:59:59");
                if (end != null && System.currentTimeMillis() > end.getTime()) return 0;
            } catch (Exception ignored) { }
        }
        String r = xsP == null ? "" : xsP;
        int p = r.matches("\\d{1,2}") ? Integer.parseInt(r) : 25;
        return Math.max(0, Math.min(90, p));
    }

    static String xsEmo() { return xsNy ? "🎉" : "🎄"; }

    static String xsTag(int p) {
        return xsNy ? Ui.L("Năm mới giảm " + p + "%", "New Year " + p + "% off") : Ui.L("Noel giảm " + p + "%", "Xmas " + p + "% off");
    }

    static String xsShort(int p) {
        return xsNy ? Ui.L("Năm mới −" + p + "%", "New Year −" + p + "%") : "Noel −" + p + "%";
    }

    static String xsSale(int p) {
        return xsNy ? Ui.L("Giảm giá năm mới " + p + "%", "New Year sale " + p + "% off") : Ui.L("Giảm giá Noel " + p + "%", "Christmas sale " + p + "% off");
    }

    /** Gộp giảm theo số lượng a% với giảm Noel b% — làm tròn như SQL v91. */
    static int join(int a, int b) { return Math.min(90, 100 - ((100 - a) * (100 - b)) / 100); }

    /** 11/12l · Áp giảm giá Noel lên giá đã tính CTV (làm tròn xuống đồng — khớp web xsApply & SQL v91). */
    static double xsApply(double v, String key) {
        long s = Math.max(0L, Math.round(v));
        int p = xs(key);
        return p > 0 ? (double) ((s * (100L - p)) / 100L) : (double) s;
    }

    /** 02/01 · #172: SQL v128 — đợt giảm giá áp dụng cả gia hạn / nâng cấp / gói test (khớp web xsRnOn / xsRnPct / xsRn / xsRnNote). */
    static boolean rnOn() { return xsRnVer >= 128; }

    static int rnPct(String key) { return rnOn() ? xs(key) : 0; }

    static double rn(double v, String key) {
        return rnPct(key) > 0 ? xsApply(v, key) : (double) Math.max(0L, Math.round(v));
    }

    static String rnNote(String key) {
        int p = rnPct(key);
        return p > 0 ? xsEmo() + " " + xsSale(p) + " · " + Ui.L("áp dụng cả gia hạn", "also for renewals") : "";
    }

    /** Nhãn giảm ngắn 1 dòng cho hộp gia hạn / gói test ("🎉 Năm mới −20%: −x đ"), "" nếu không giảm. */
    static String rnSave(double raw, double after, String key) {
        int p = rnPct(key);
        long sv = Math.max(0L, Math.round(raw) - Math.round(after));
        return p > 0 && sv > 0 ? xsEmo() + " " + xsShort(p) + ": −" + Ui.vnd(sv) : "";
    }

    /** 11/12l · Giá "từ …" sau giảm giá Noel (khớp web xsLow). */
    static double xsLow(double v, String key) {
        int p = xs(key);
        return p > 0 ? v * (100 - p) / 100.0 : v;
    }

    private static int intVal(Object o) {
        if (!(o instanceof Number)) return -1;
        double d = ((Number) o).doubleValue();
        if (!Double.isFinite(d) || d != Math.floor(d)) return -1;
        return (int) d;
    }

    /** Danh sách bậc hợp lệ (đã sắp theo q tăng dần, tối đa 5 bậc). Trả rỗng nếu chưa bật v86. */
    static List<Tier> tiers(String key) {
        List<Tier> out = new ArrayList<>();
        if (!on() || cfg == null || key == null || key.isEmpty()) return out;
        JSONArray a = cfg.optJSONArray(key);
        if (a == null) return out;
        TreeMap<Integer, Integer> map = new TreeMap<>();
        for (int i = 0; i < a.length(); i++) {
            JSONObject o = a.optJSONObject(i);
            if (o == null) continue;
            int q = intVal(o.opt("q")), p = intVal(o.opt("p"));
            if (q < 2 || q > 999999999 || p < 1 || p > 90) continue;
            map.put(q, p);                                           // trùng q thì giữ bậc sau
        }
        for (Map.Entry<Integer, Integer> e : map.entrySet()) {
            if (out.size() >= 5) break;
            out.add(new Tier(e.getKey(), e.getValue()));
        }
        return out;
    }

    /** % giảm của đơn (0 nếu chưa bật hoặc không đạt bậc nào). */
    static int pct(String key, int qty) {
        int pct = 0;
        if (qty >= 2) for (Tier t : tiers(key)) if (t.q <= qty) pct = t.p;
        int x = xs(key);
        return x > 0 ? join(pct, x) : pct;                          // 07/12 · 🎄 gộp giảm giá Noel
    }

    /** Bậc giảm cao nhất (dùng cho giá "từ …" và nhãn ưu đãi). */
    static Tier best(String key) {
        Tier b = null;
        for (Tier t : tiers(key)) if (b == null || t.p > b.p || (t.p == b.p && t.q < b.q)) b = t;
        return b;
    }

    /** Bậc kế tiếp có % cao hơn bậc đang đạt (để gợi ý "Mua thêm …"). */
    static Tier next(String key, int qty) {
        int n = Math.max(1, qty);
        Tier hit = null;
        List<Tier> ts = tiers(key);
        for (Tier t : ts) if (t.q <= n) hit = t;
        for (Tier t : ts) if (t.q > n && (hit == null || t.p > hit.p)) return t;
        return null;
    }

    /** Áp giảm theo số lượng lên tạm tính (làm tròn xuống đồng — khớp máy chủ & web). */
    static double apply(double sub, String key, int qty) {
        long s = Math.max(0L, Math.round(sub));
        int p = pct(key, qty);
        return p > 0 ? (double) ((s * (100L - p)) / 100L) : (double) s;
    }

    /** Giá thấp nhất sau bậc giảm cao nhất (cho hiển thị "từ …"). */
    static double low(double v, String key) {
        Tier b = best(key);
        int x = xs(key), p = x > 0 ? join(b != null ? b.p : 0, x) : (b != null ? b.p : 0);
        return p > 0 ? v * (100 - p) / 100.0 : v;
    }

    /** Nhãn ngắn trên thẻ sản phẩm: "🏷️ Mua ≥ 5 giảm 10%" / "🏷️ Mua nhiều giảm đến 12%". */
    static String badge(String key) {
        List<Tier> ts = tiers(key);
        Tier b = best(key);
        int x = xs(key);
        String noel = x > 0 ? xsEmo() + " " + xsTag(x) : "";
        if (b == null) return noel;
        String t = ts.size() > 1
                ? Ui.L("🏷️ Mua nhiều giảm đến " + b.p + "%", "🏷️ Bulk save up to " + b.p + "%")
                : Ui.L("🏷️ Mua ≥ " + b.q + " giảm " + b.p + "%", "🏷️ Buy " + b.q + "+ save " + b.p + "%");
        return noel.isEmpty() ? t : noel + " · " + t;
    }

    /** Gợi ý trong hộp đặt mua: dòng giảm đang đạt + gợi ý bậc kế tiếp. */
    static String hint(String key, int qty, double sub0) {
        List<Tier> ts = tiers(key);
        int x = xs(key);
        if (ts.isEmpty() && x <= 0) return "";
        int n = Math.max(1, qty);
        Tier hit = null;
        for (Tier t : ts) if (t.q <= n) hit = t;
        Tier nxt = next(key, n);
        StringBuilder sb = new StringBuilder();
        if (hit != null) {
            double after = apply(sub0, key, n);
            long saved = Math.max(0L, Math.round(sub0) - Math.round(after));
            sb.append("🏷️ ").append(Ui.L("Giảm " + hit.p + "% (mua ≥ " + hit.q + ")", hit.p + "% off (buy " + hit.q + "+)"));
            if (saved > 0 && x <= 0) sb.append(": −").append(Ui.vnd(saved));
        }
        if (x > 0) {
            long sv = Math.max(0L, Math.round(sub0) - Math.round(apply(sub0, key, n)));
            String line = xsEmo() + " " + xsSale(x)
                    + (hit != null ? Ui.L(" + mua nhiều " + hit.p + "%", " + " + hit.p + "% bulk") : "") + (sv > 0 ? ": −" + Ui.vnd(sv) : "");
            sb.insert(0, sb.length() > 0 ? line + "\n" : line);
        }
        if (nxt != null) {
            if (sb.length() > 0) sb.append("\n");
            int need = nxt.q - n;
            sb.append("💡 ").append(Ui.L("Mua thêm " + need + " để được giảm " + nxt.p + "%", "Add " + need + " more to get " + nxt.p + "% off"));
        }
        return sb.toString();
    }
}
